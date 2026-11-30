"""Runtime health and capability inspection endpoint."""

from fastapi import APIRouter

from app.ai.audio_sync import find_ffmpeg_binary
from app.core.config import get_settings

router = APIRouter(prefix="/health", tags=["Health"])


def _can_import_torch() -> bool:
    try:
        import torch  # noqa: F401
        return True
    except Exception:
        return False


def _can_import_mediapipe() -> bool:
    try:
        import mediapipe  # noqa: F401
        return True
    except Exception:
        return False


@router.get("")
def health_check():
    settings = get_settings()
    ffmpeg_path = find_ffmpeg_binary("ffmpeg")
    ffprobe_path = find_ffmpeg_binary("ffprobe")
    torch_ok = _can_import_torch()
    mp_ok = _can_import_mediapipe()
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database_backend": "postgresql" if "postgresql" in settings.DATABASE_URL else "sqlite",
        "celery_enabled": settings.celery_enabled,
        "ffmpeg_available": bool(ffmpeg_path),
        "ffprobe_available": bool(ffprobe_path),
        "hf_models_enabled": settings.ENABLE_HF_MODELS,
        "hf_image_model": settings.HF_IMAGE_DETECTOR_MODEL,
        "hf_deepfake_model": settings.HF_DEEPFAKE_FACE_MODEL,
        "mediapipe_installed": mp_ok,
        "torch_installed": torch_ok,
    }
