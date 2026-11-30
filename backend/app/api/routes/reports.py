"""Verification history, detailed JSON reports, privacy delete, and PDF export endpoints."""

import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.verification import VerificationRecord
from app.schemas.verification import ReportSummaryItem
from app.services.report_pdf import build_verification_pdf

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("", response_model=List[ReportSummaryItem])
def list_recent_reports(limit: int = 25, db: Session = Depends(get_db)):
    rows = (
        db.query(VerificationRecord)
        .order_by(VerificationRecord.created_at.desc())
        .limit(min(limit, 100))
        .all()
    )
    return [
        ReportSummaryItem(
            id=r.id,
            media_type=r.media_type,
            status=r.status,
            filename=r.filename,
            prediction=r.prediction,
            confidence_score=r.confidence_score,
            processing_ms=r.processing_ms,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/{record_id}")
def get_report_detail(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(VerificationRecord).filter(VerificationRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification report not found.")
    return json.loads(rec.report_json)


@router.get("/{record_id}/pdf")
def download_report_pdf(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(VerificationRecord).filter(VerificationRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification report not found.")

    pdf_bytes = build_verification_pdf(rec)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="veritrust-report-{record_id}.pdf"'},
    )


@router.delete("/{record_id}")
def delete_report(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(VerificationRecord).filter(VerificationRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification report not found.")
    db.delete(rec)
    db.commit()
    return {"deleted": True, "id": record_id}
