"""Security, upload validation, magic-byte inspection, and ephemeral cleanup."""

import hashlib
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Tuple
from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm"}

ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_VIDEO_MIMES = {
    "video/mp4",
    "video/quicktime",
    "video/webm",
    "application/octet-stream",  # some browsers send generic MIME for .mov/.webm
}

DANGEROUS_PREFIXES = (
    b"MZ",        # Windows PE/EXE
    b"\x7fELF",   # Linux ELF
    b"#!",        # Shell script
    b"<?php",     # PHP
    b"<script",   # HTML/JS
    b"<!DOCTYPE",
)


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from user-supplied filenames."""
    base = Path(filename or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "upload"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_image_magic(data: bytes) -> str | None:
    """Identify image format strictly from file header bytes."""
    if len(data) < 12:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def detect_video_magic(data: bytes) -> str | None:
    """Identify video container format from magic bytes."""
    if len(data) < 12:
        return None
    # ISO Base Media File Format (MP4 / MOV) has 'ftyp' at bytes 4..8
    if data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand == b"qt  ":
            return "mov"
        return "mp4"
    # Matroska / WebM EBML header
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    return None


def assert_not_malicious_payload(data: bytes) -> None:
    head = data[:64].lstrip()
    for prefix in DANGEROUS_PREFIXES:
        if head.lower().startswith(prefix.lower()):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file failed security inspection (disallowed executable or script header).",
            )


async def validate_and_read_upload(
    file: UploadFile,
    media_kind: str,
) -> Tuple[bytes, str, str, str]:
    """
    Validate extension, MIME type, byte size, and magic bytes.
    Returns (raw_bytes, safe_filename, detected_format, sha256_hex).
    """
    settings = get_settings()
    safe_name = sanitize_filename(file.filename or f"upload.{media_kind}")
    ext = Path(safe_name).suffix.lower()
    content_type = (file.content_type or "").lower().split(";")[0].strip()

    if media_kind == "image":
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported image extension '{ext}'. Allowed: JPG, JPEG, PNG, WEBP.",
            )
        if content_type and content_type not in ALLOWED_IMAGE_MIMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported image MIME type '{content_type}'.",
            )
        max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    elif media_kind == "video":
        if ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported video extension '{ext}'. Allowed: MP4, MOV, WEBM.",
            )
        if content_type and content_type not in ALLOWED_VIDEO_MIMES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported video MIME type '{content_type}'.",
            )
        max_bytes = settings.MAX_VIDEO_SIZE_MB * 1024 * 1024
    else:
        raise ValueError(f"Unknown media_kind: {media_kind}")

    # Read up to max_bytes + 1 to avoid loading oversized payloads into RAM
    data = await file.read(max_bytes + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(data) > max_bytes:
        limit_mb = settings.MAX_IMAGE_SIZE_MB if media_kind == "image" else settings.MAX_VIDEO_SIZE_MB
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {limit_mb} MB.",
        )

    assert_not_malicious_payload(data)

    if media_kind == "image":
        detected = detect_image_magic(data)
        if not detected:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a valid JPG, PNG, or WEBP image.",
            )
    else:
        detected = detect_video_magic(data)
        if not detected:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a valid MP4, MOV, or WEBM video container.",
            )

    return data, safe_name, detected, compute_sha256(data)


def create_ephemeral_job_dir(prefix: str = "job") -> Tuple[str, Path]:
    """Create an isolated temporary directory for one analysis job."""
    settings = get_settings()
    job_id = f"{prefix}_{uuid.uuid4().hex[:12]}"
    job_dir = settings.TEMP_ROOT / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    return job_id, job_dir


def delete_ephemeral_job_dir(job_dir: Path) -> None:
    """Securely remove temporary media directory after processing."""
    if job_dir and job_dir.exists():
        shutil.rmtree(job_dir, ignore_errors=True)


def sweep_expired_temp_dirs() -> int:
    """Delete any temp job directories older than TEMP_UPLOAD_TTL_SECONDS."""
    settings = get_settings()
    if not settings.TEMP_ROOT.exists():
        return 0
    now = time.time()
    removed = 0
    for entry in settings.TEMP_ROOT.iterdir():
        if entry.is_dir():
            age = now - entry.stat().st_mtime
            if age > settings.TEMP_UPLOAD_TTL_SECONDS:
                shutil.rmtree(entry, ignore_errors=True)
                removed += 1
    return removed
