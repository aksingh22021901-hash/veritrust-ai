"""Image verification REST endpoint."""

import uuid
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.ai.image_detector import analyze_image
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_ephemeral_job_dir,
    delete_ephemeral_job_dir,
    validate_and_read_upload,
)
from app.models.verification import VerificationRecord
from app.schemas.verification import ImageAnalysisResult

router = APIRouter(prefix="/image", tags=["Image Verification"])


@router.post("/analyze", response_model=ImageAnalysisResult)
async def analyze_uploaded_image(
    file: UploadFile = File(...),
    save_result: bool = Form(False),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_bytes, safe_name, detected_fmt, sha256_hex = await validate_and_read_upload(file, "image")
    record_id = f"img_{uuid.uuid4().hex[:12]}"
    _, job_dir = create_ephemeral_job_dir("img")

    try:
        # Write briefly to isolated temp sandbox if needed for forensic trace; always auto-deleted
        temp_file = job_dir / safe_name
        temp_file.write_bytes(raw_bytes)

        result = analyze_image(
            raw_bytes=raw_bytes,
            filename=safe_name,
            detected_format=detected_fmt,
            sha256_hex=sha256_hex,
            record_id=record_id,
            saved_by_user=save_result,
        )

        rec = VerificationRecord(
            id=record_id,
            media_type="image",
            status="completed",
            filename=safe_name,
            file_sha256=sha256_hex,
            prediction=result.prediction,
            confidence_score=result.confidence_score,
            saved_by_user=save_result,
            report_json=result.model_dump_json(),
            processing_ms=result.processing_info.processing_ms,
        )
        db.add(rec)
        db.commit()
        return result
    finally:
        if settings.AUTO_DELETE_MEDIA or not save_result:
            delete_ephemeral_job_dir(job_dir)
