"""Background verification job execution (works both via Celery worker and FastAPI BackgroundTasks)."""

import json
from pathlib import Path

from app.ai.video_detector import analyze_video
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import delete_ephemeral_job_dir
from app.models.verification import VerificationRecord
from app.workers.celery_app import celery_app


def execute_video_job(
    record_id: str,
    video_path_str: str,
    job_dir_str: str,
    filename: str,
    sha256_hex: str,
    saved_by_user: bool = False,
) -> None:
    """Run video pipeline, persist JSON summary to DB, and always delete ephemeral media."""
    settings = get_settings()
    video_path = Path(video_path_str)
    job_dir = Path(job_dir_str)
    db = SessionLocal()
    try:
        rec = db.query(VerificationRecord).filter(VerificationRecord.id == record_id).first()
        if rec:
            rec.status = "processing"
            db.commit()

        result = analyze_video(
            video_path=video_path,
            job_dir=job_dir,
            filename=filename,
            sha256_hex=sha256_hex,
            record_id=record_id,
            saved_by_user=saved_by_user,
        )

        rec = db.query(VerificationRecord).filter(VerificationRecord.id == record_id).first()
        if rec:
            rec.status = result.status
            rec.prediction = result.prediction
            rec.confidence_score = result.confidence_score
            rec.processing_ms = result.processing_info.processing_ms if result.processing_info else 0
            rec.report_json = result.model_dump_json()
            db.commit()
    except Exception as exc:
        rec = db.query(VerificationRecord).filter(VerificationRecord.id == record_id).first()
        if rec:
            rec.status = "failed"
            rec.prediction = "Inconclusive"
            rec.report_json = json.dumps(
                {
                    "id": record_id,
                    "media_type": "video",
                    "status": "failed",
                    "filename": filename,
                    "file_sha256": sha256_hex,
                    "prediction": "Inconclusive",
                    "confidence_score": 0.0,
                    "explanation": f"Video analysis failed: {exc}",
                    "limitations": ["Processing error occurred during video extraction or inference."],
                }
            )
            db.commit()
    finally:
        db.close()
        if settings.AUTO_DELETE_MEDIA:
            delete_ephemeral_job_dir(job_dir)


@celery_app.task(name="veritrust.process_video")
def process_video_celery_task(
    record_id: str,
    video_path_str: str,
    job_dir_str: str,
    filename: str,
    sha256_hex: str,
    saved_by_user: bool = False,
) -> str:
    execute_video_job(
        record_id=record_id,
        video_path_str=video_path_str,
        job_dir_str=job_dir_str,
        filename=filename,
        sha256_hex=sha256_hex,
        saved_by_user=saved_by_user,
    )
    return record_id
