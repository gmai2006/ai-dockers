from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "EgoBlur-ONNX-Service"
    log_level: str = "INFO"
    face_model_path: str = "/app/models/ego_blur_face.onnx"
    lp_model_path: str = "/app/models/ego_blur_lp.onnx"
    default_face_threshold: float = 0.15
    default_lp_threshold: float = 0.15
    max_image_size_mb: int = 15
    onnx_intra_op_threads: int = 4

    class Config:
        env_file = ".env"


settings = Settings()
