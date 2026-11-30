"""Video deepfake verification REST endpoints (async job dispatch + polling)."""

import json
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_ephemeral_job_dir, validate_and_read_upload
from app.models.verification import VerificationRecord
from app.schemas.verification import VideoAnalysisResult
from app.workers.tasks import execute_video_job, process_video_celery_task

router = APIRouter(prefix="/video", tags=["Video Verification"])


@router.post("/analyze", response_model=VideoAnalysisResult)
async def analyze_uploaded_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    save_result: bool = Form(False),
    sync_mode: bool = Form(False),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    raw_bytes, safe_name, _, sha256_hex = await validate_and_read_upload(file, "video")
    record_id = f"vid_{uuid.uuid4().hex[:12]}"
    _, job_dir = create_ephemeral_job_dir("vid")
    video_path = job_dir / safe_name
    video_path.write_bytes(raw_bytes)

    initial = VideoAnalysisResult(
        id=record_id,
        status="queued",
        filename=safe_name,
        file_sha256=sha256_hex,
        prediction="Inconclusive",
        confidence_score=0.0,
        explanation="Video queued for FFmpeg frame extraction and deepfake pipeline analysis.",
    )
    rec = VerificationRecord(
        id=record_id,
        media_type="video",
        status="queued",
        filename=safe_name,
        file_sha256=sha256_hex,
        prediction="Inconclusive",
        confidence_score=0.0,
        saved_by_user=save_result,
        report_json=initial.model_dump_json(),
    )
    db.add(rec)
    db.commit()

    if sync_mode:
        execute_video_job(
            record_id=record_id,
            video_path_str=str(video_path),
            job_dir_str=str(job_dir),
            filename=safe_name,
            sha256_hex=sha256_hex,
            saved_by_user=save_result,
        )
        db.refresh(rec)
        return VideoAnalysisResult(**json.loads(rec.report_json))

    if settings.celery_enabled:
        process_video_celery_task.delay(
            record_id=record_id,
            video_path_str=str(video_path),
            job_dir_str=str(job_dir),
            filename=safe_name,
            sha256_hex=sha256_hex,
            saved_by_user=save_result,
        )
    else:
        background_tasks.add_task(
            execute_video_job,
            record_id=record_id,
            video_path_str=str(video_path),
            job_dir_str=str(job_dir),
            filename=safe_name,
            sha256_hex=sha256_hex,
            saved_by_user=save_result,
        )

    return initial


@router.get("/{record_id}", response_model=VideoAnalysisResult)
def get_video_analysis_status(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(VerificationRecord).filter(
        VerificationRecord.id == record_id,
        VerificationRecord.media_type == "video",
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Video analysis job not found.")
    return VideoAnalysisResult(**json.loads(rec.report_json))
