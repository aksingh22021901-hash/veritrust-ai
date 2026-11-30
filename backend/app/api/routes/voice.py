"""Voice Assistant REST endpoint supporting English and Hindi commands + report explanations."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.ai.voice_assistant import process_voice_query
from app.core.database import get_db
from app.schemas.verification import VoiceQueryRequest, VoiceQueryResponse

router = APIRouter(prefix="/voice", tags=["Voice Assistant"])


@router.post("/query", response_model=VoiceQueryResponse)
def query_voice_assistant(req: VoiceQueryRequest, db: Session = Depends(get_db)):
    return process_voice_query(
        text=req.text,
        language=req.language,
        db=db,
        latest_report_id=req.latest_report_id,
    )
