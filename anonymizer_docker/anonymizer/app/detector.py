import os
from typing import Dict, List, Tuple

import cv2
import numpy as np
import onnxruntime as ort

from app.config import settings


class EgoBlurOnnxEngine:
    def __init__(self) -> None:
        self.sessions: Dict[str, ort.InferenceSession] = {}
        self._load_models()

    def _create_session(self, model_path: str) -> ort.InferenceSession:
        sess_options = ort.SessionOptions()
        sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess_options.intra_op_num_threads = settings.onnx_intra_op_threads

        providers = ["CPUExecutionProvider"]
        if "CUDAExecutionProvider" in ort.get_available_providers():
            providers.insert(0, "CUDAExecutionProvider")

        return ort.InferenceSession(model_path, sess_options=sess_options, providers=providers)

    def _load_models(self) -> None:
        if os.path.exists(settings.face_model_path):
            self.sessions["face"] = self._create_session(settings.face_model_path)
        if os.path.exists(settings.lp_model_path):
            self.sessions["lp"] = self._create_session(settings.lp_model_path)

        if not self.sessions:
            raise RuntimeError(
                f"No ONNX models found at {settings.face_model_path} or {settings.lp_model_path}"
            )

    def detect(
        self,
        image_rgb: np.ndarray,
        face_threshold: float,
        lp_threshold: float,
        blur_faces: bool = True,
        blur_plates: bool = True,
    ) -> Tuple[List[Tuple[int, int, int, int]], int, int]:
        """Run ONNX inference and return bounding boxes plus counts."""
        # HWC uint8 -> CHW float32, pixel values kept in [0..255]: EgoBlur normalises inside the model (as Meta's
        # script_demo.py feeds it). Scaling to [0..1] here made it find nothing (checked 2026-12-15 on its demo photo).
        chw_tensor = np.ascontiguousarray(np.transpose(image_rgb.astype(np.float32), (2, 0, 1)))
        h, w, _ = image_rgb.shape

        all_boxes: List[Tuple[int, int, int, int]] = []
        face_count = 0
        plate_count = 0

        if blur_faces and "face" in self.sessions:
            face_boxes = self._run_session(self.sessions["face"], chw_tensor, face_threshold, w, h)
            face_count = len(face_boxes)
            all_boxes.extend(face_boxes)

        if blur_plates and "lp" in self.sessions:
            lp_boxes = self._run_session(self.sessions["lp"], chw_tensor, lp_threshold, w, h)
            plate_count = len(lp_boxes)
            all_boxes.extend(lp_boxes)

        return all_boxes, face_count, plate_count

    @staticmethod
    def _run_session(
        session: ort.InferenceSession,
        chw_tensor: np.ndarray,
        threshold: float,
        img_w: int,
        img_h: int,
    ) -> List[Tuple[int, int, int, int]]:
        input_name = session.get_inputs()[0].name
        outputs = session.run(None, {input_name: chw_tensor})

        # Outputs exported as [boxes, labels, scores]
        boxes = outputs[0]
        scores = outputs[2]

        valid_boxes: List[Tuple[int, int, int, int]] = []
        for box, score in zip(boxes, scores):
            if float(score) >= threshold:
                x1 = max(0, int(box[0]))
                y1 = max(0, int(box[1]))
                x2 = min(img_w, int(box[2]))
                y2 = min(img_h, int(box[3]))
                if x2 > x1 and y2 > y1:
                    valid_boxes.append((x1, y1, x2, y2))
        return valid_boxes

    @staticmethod
    def apply_elliptical_blur(
        image_bgr: np.ndarray, boxes: List[Tuple[int, int, int, int]]
    ) -> np.ndarray:
        """Apply smooth elliptical Gaussian blur over detected regions."""
        result = image_bgr.copy()
        for x1, y1, x2, y2 in boxes:
            roi = result[y1:y2, x1:x2]
            bw, bh = x2 - x1, y2 - y1

            # Kernel dimensions must be odd integers scaled to box size
            kx = max(15, (bw // 3) | 1)
            ky = max(15, (bh // 3) | 1)
            blurred_roi = cv2.GaussianBlur(roi, (kx, ky), 0)

            mask = np.zeros((bh, bw), dtype=np.uint8)
            cv2.ellipse(mask, (bw // 2, bh // 2), (bw // 2, bh // 2), 0, 0, 360, 255, -1)

            mask_3c = cv2.merge([mask, mask, mask])
            result[y1:y2, x1:x2] = np.where(mask_3c == 255, blurred_roi, roi)

        return result
