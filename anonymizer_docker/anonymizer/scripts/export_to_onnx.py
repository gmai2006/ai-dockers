import argparse
import os
import torch
import torchvision  # noqa: F401  registers torchvision::nms, which the EgoBlur TorchScript calls


def export_jit_to_onnx(jit_path: str, onnx_path: str, opset: int = 17) -> None:
    print(f"Loading TorchScript model from {jit_path}...")
    model = torch.jit.load(jit_path, map_location="cpu").eval()

    # Dummy input tensor: [Channels, Height, Width] float32, pixel values in [0, 255] (what the model expects)
    dummy_input = torch.rand(3, 720, 1280, dtype=torch.float32) * 255

    print(f"Exporting to {onnx_path} (opset {opset})...")
    torch.onnx.export(
        model,
        dummy_input,
        onnx_path,
        export_params=True,
        opset_version=opset,
        do_constant_folding=True,
        input_names=["image"],
        output_names=["boxes", "labels", "scores"],
        dynamic_axes={
            "image": {1: "height", 2: "width"},
            "boxes": {0: "num_detections"},
            "labels": {0: "num_detections"},
            "scores": {0: "num_detections"},
        },
    )
    print(f"Successfully exported {onnx_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export EgoBlur .jit to .onnx")
    parser.add_argument("--face-jit", required=True, help="Path to ego_blur_face_gen2.jit")
    parser.add_argument("--lp-jit", required=True, help="Path to ego_blur_lp_gen2.jit")
    parser.add_argument("--out-dir", default=os.path.expanduser("/srv/models/egoblur"), help="Output directory for .onnx files")
    args = parser.parse_args()

    export_jit_to_onnx(args.face_jit, f"{args.out_dir}/ego_blur_face.onnx")
    export_jit_to_onnx(args.lp_jit, f"{args.out_dir}/ego_blur_lp.onnx")
