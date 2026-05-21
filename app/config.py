"""Application configuration via environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:3000"

    storage_dir: str = "./storage"
    max_upload_mb: int = 20
    # Downscale before CV (640–768 for Render <512MB; 1280+ locally)
    max_image_dimension: int = 1280
    # false on Render — uses OpenCV segmentation only (~300MB less RAM than rembg)
    use_rembg: bool = True
    # silueta | u2netp | u2net — only when use_rembg=true
    rembg_model: str = "u2netp"
    # Omit huge base64 fields in JSON when false (frontend can use image_url)
    include_base64: bool = True

    hf_api_token: str = ""
    hf_model: str = "stabilityai/stable-diffusion-xl-base-1.0"

    stability_api_key: str = ""
    stability_api_host: str = "https://api.stability.ai"

    enable_sam: bool = False
    sam_checkpoint_path: str = ""

    mongodb_uri: str = ""
    mongodb_db: str = "textile_ai"

    @property
    def cors_origin_list(self) -> list[str]:
        """Normalize origins for CORSMiddleware (exact match, no trailing slash)."""
        origins: list[str] = []
        for raw in self.cors_origins.split(","):
            origin = raw.strip().rstrip("/")
            if origin and origin not in origins:
                origins.append(origin)
        return origins

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
