"""Webcam-based Human Liveness Verification API routes."""

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.ai.liveness import (
    LIVENESS_DISCLAIMER,
    decode_base64_frame,
    evaluate_challenge_step,
    extract_liveness_metrics,
    generate_random_challenges,
)
from app.core.config import get_settings
from app.core.database import get_db
from app.models.verification import LivenessSession, VerificationRecord
from app.schemas.verification import (
    DetectionIndicator,
    LivenessAttemptLog,
    LivenessChallengeItem,
    LivenessEvaluateRequest,
    LivenessEvaluateResponse,
    LivenessStartRequest,
    LivenessStartResponse,
)

router = APIRouter(prefix="/liveness", tags=["Human Liveness"])

# Ephemeral in-memory blink state machine per session (no biometric vectors retained)
_SESSION_BLINK_STATE: Dict[str, Dict[str, Any]] = {}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@router.post("/start", response_model=LivenessStartResponse)
def start_liveness_session(req: LivenessStartRequest, db: Session = Depends(get_db)):
    if not req.consent_granted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user consent is required before starting webcam human verification.",
        )

    settings = get_settings()
    session_id = f"live_{uuid.uuid4().hex[:12]}"
    challenges = generate_random_challenges(req.num_challenges)
    expires_at = _utcnow() + timedelta(seconds=settings.LIVENESS_SESSION_TTL_SECONDS)

    row = LivenessSession(
        session_id=session_id,
        consent_granted=True,
        challenges_json=json.dumps([c.model_dump() for c in challenges]),
        current_step_index=0,
        attempt_logs_json=json.dumps([]),
        status="active",
        confidence_score=0.0,
        expires_at=expires_at,
    )
    db.add(row)
    db.commit()
    _SESSION_BLINK_STATE[session_id] = {}

    return LivenessStartResponse(
        session_id=session_id,
        status="active",
        expires_at=expires_at,
        ttl_seconds=settings.LIVENESS_SESSION_TTL_SECONDS,
        challenges=challenges,
        disclaimer=LIVENESS_DISCLAIMER,
    )


@router.post("/evaluate", response_model=LivenessEvaluateResponse)
def evaluate_liveness_frame(req: LivenessEvaluateRequest, db: Session = Depends(get_db)):
    row = db.query(LivenessSession).filter(LivenessSession.session_id == req.session_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Liveness session not found.")

    challenges = [LivenessChallengeItem(**c) for c in json.loads(row.challenges_json)]
    logs = [LivenessAttemptLog(**l) for l in json.loads(row.attempt_logs_json)]

    if _utcnow() > _ensure_aware(row.expires_at) and row.status == "active":
        row.status = "expired"
        db.commit()

    if row.status != "active":
        return LivenessEvaluateResponse(
            session_id=row.session_id,
            status=row.status,  # type: ignore[arg-type]
            current_step_index=row.current_step_index,
            total_steps=len(challenges),
            step_passed=False,
            confidence_score=row.confidence_score,
            metrics={},
            feedback_en=f"Session already ended with status: {row.status}.",
            feedback_hi=f"सत्र पहले ही समाप्त हो चुका है ({row.status})।",
            challenges=challenges,
            attempt_logs=logs,
            disclaimer=LIVENESS_DISCLAIMER,
        )

    bgr = decode_base64_frame(req.frame_base64)
    if bgr is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid webcam frame payload.")

    metrics = extract_liveness_metrics(bgr)
    idx = min(row.current_step_index, len(challenges) - 1)
    active_challenge = challenges[idx]

    state = _SESSION_BLINK_STATE.setdefault(row.session_id, {})
    step_passed, fb_en, fb_hi, updated_state = evaluate_challenge_step(active_challenge.code, metrics, state)
    _SESSION_BLINK_STATE[row.session_id] = updated_state

    logs.append(
        LivenessAttemptLog(
            timestamp_utc=_utcnow().isoformat(),
            step_index=idx,
            challenge_code=active_challenge.code,
            passed_step=step_passed,
            metrics=metrics,
            note=fb_en,
        )
    )
    # Cap stored log entries to last 40 frames
    logs = logs[-40:]

    report_id: str | None = None
    if step_passed:
        challenges[idx].completed = True
        row.current_step_index = idx + 1
        _SESSION_BLINK_STATE[row.session_id] = {}  # reset blink tracker for next step

        if row.current_step_index >= len(challenges):
            row.status = "passed"
            sharp = float(metrics.get("sharpness", 80.0))
            sharp_bonus = min(10.0, sharp / 30.0)
            row.confidence_score = round(min(92.0, 76.0 + sharp_bonus), 1)

            # Save final session summary into VerificationRecord for Unified Report / PDF Export
            report_id = f"rep_{row.session_id}"
            indicators: List[Dict[str, Any]] = [
                DetectionIndicator(
                    name=f"Challenge {c.step + 1}: {c.code}",
                    category="liveness",
                    severity="info",
                    score=1.0,
                    summary=f"Completed: {c.instruction_en}",
                ).model_dump()
                for c in challenges
            ]
            report_payload = {
                "id": report_id,
                "media_type": "liveness",
                "status": "completed",
                "filename": f"Live Webcam Session ({row.session_id})",
                "file_sha256": "",
                "prediction": "Passed",
                "confidence_score": row.confidence_score,
                "explanation": f"User completed all {len(challenges)} randomized webcam challenges within the session timeout using {metrics.get('engine', 'cv')}.",
                "indicators": indicators,
                "attempt_logs": [l.model_dump() for l in logs],
                "limitations": [
                    LIVENESS_DISCLAIMER,
                    "No facial recognition or persistent biometric identity template was stored.",
                ],
                "processing_info": {
                    "pipeline": "Consent -> Randomized Challenge -> MediaPipe/OpenCV Landmarks -> Session Audit",
                    "processing_ms": 0,
                    "auto_deleted_temp_media": True,
                    "saved_to_history": True,
                    "timestamp_utc": _utcnow().isoformat(),
                },
            }
            rec = VerificationRecord(
                id=report_id,
                media_type="liveness",
                status="completed",
                filename=f"Live Session {row.session_id}",
                file_sha256="",
                prediction="Passed",
                confidence_score=row.confidence_score,
                saved_by_user=True,
                report_json=json.dumps(report_payload),
                processing_ms=0,
            )
            db.add(rec)
            _SESSION_BLINK_STATE.pop(row.session_id, None)

    row.challenges_json = json.dumps([c.model_dump() for c in challenges])
    row.attempt_logs_json = json.dumps([l.model_dump() for l in logs])
    db.commit()

    return LivenessEvaluateResponse(
        session_id=row.session_id,
        status=row.status,  # type: ignore[arg-type]
        current_step_index=row.current_step_index,
        total_steps=len(challenges),
        step_passed=step_passed,
        confidence_score=row.confidence_score,
        metrics=metrics,
        feedback_en=fb_en,
        feedback_hi=fb_hi,
        challenges=challenges,
        attempt_logs=logs,
        report_id=report_id,
        disclaimer=LIVENESS_DISCLAIMER,
    )
