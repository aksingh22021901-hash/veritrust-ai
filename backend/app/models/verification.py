"""SQLAlchemy ORM models for verification records, async jobs, and liveness logs."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VerificationRecord(Base):
    """Stores verification results without retaining raw uploaded media unless opted in."""

    __tablename__ = "verification_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    media_type: Mapped[str] = mapped_column(String(20), index=True)  # image | video | liveness
    status: Mapped[str] = mapped_column(String(24), default="completed", index=True)  # queued | processing | completed | failed
    filename: Mapped[str] = mapped_column(String(255), default="")
    file_sha256: Mapped[str] = mapped_column(String(64), default="", index=True)
    prediction: Mapped[str] = mapped_column(String(64), default="Inconclusive")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    saved_by_user: Mapped[bool] = mapped_column(Boolean, default=False)
    report_json: Mapped[str] = mapped_column(Text, default="{}")
    processing_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class LivenessSession(Base):
    """Tracks randomized webcam liveness challenges, TTL expiry, and attempt logs."""

    __tablename__ = "liveness_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    consent_granted: Mapped[bool] = mapped_column(Boolean, default=False)
    challenges_json: Mapped[str] = mapped_column(Text, default="[]")
    current_step_index: Mapped[int] = mapped_column(Integer, default=0)
    attempt_logs_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(24), default="active")  # active | passed | failed | expired
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
