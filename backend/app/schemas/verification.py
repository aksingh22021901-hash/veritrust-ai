"""Pydantic v2 request and response schemas for all verification endpoints."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


ImageVerdict = Literal[
    "Likely Authentic",
    "Potentially AI Generated",
    "Potentially Manipulated",
    "Inconclusive",
]

VideoVerdict = Literal[
    "Likely Authentic",
    "Potentially Deepfake / Manipulated",
    "Potentially AI Generated",
    "Inconclusive",
]


class DetectionIndicator(BaseModel):
    name: str
    category: Literal["model", "metadata", "provenance", "forensic", "temporal", "audio_sync", "liveness"]
    severity: Literal["low", "medium", "high", "info"]
    score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    summary: str
    details: Optional[str] = None


class ProvenanceReport(BaseModel):
    has_exif: bool = False
    camera_make: Optional[str] = None
    camera_model: Optional[str] = None
    software: Optional[str] = None
    ai_software_signature: Optional[str] = None
    c2pa_detected: bool = False
    c2pa_status: str = "Not Found"
    metadata_tags: Dict[str, Any] = Field(default_factory=dict)


class ModelPredictionDetail(BaseModel):
    model_id: str
    available: bool
    mode: Literal["huggingface_vit", "inconclusive_unavailable"]
    raw_label: Optional[str] = None
    ai_probability: Optional[float] = None
    note: str


class ProcessingInfo(BaseModel):
    pipeline: str
    processing_ms: int
    auto_deleted_temp_media: bool = True
    saved_to_history: bool = False
    timestamp_utc: datetime


class ForensicHeatmapData(BaseModel):
    available: bool
    heatmap_base64: Optional[str] = None
    overlay_base64: Optional[str] = None
    ela_mean_score: float = 0.0
    noise_inconsistency_score: float = 0.0
    high_freq_anomaly_score: float = 0.0
    suspicious_regions: List[Dict[str, Any]] = Field(default_factory=list)
    explanation: str = ""


class ImageAnalysisResult(BaseModel):
    id: str
    media_type: Literal["image"] = "image"
    filename: str
    file_sha256: str
    width: int
    height: int
    format: str
    prediction: ImageVerdict
    confidence_score: float = Field(ge=0.0, le=100.0)
    explanation: str
    indicators: List[DetectionIndicator]
    provenance: ProvenanceReport
    model_prediction: ModelPredictionDetail
    forensic_heatmap: ForensicHeatmapData
    limitations: List[str]
    processing_info: ProcessingInfo


class SuspiciousTimestamp(BaseModel):
    timestamp_sec: float
    frame_index: int
    anomaly_score: float = Field(ge=0.0, le=1.0)
    reason: str
    deepfake_probability: Optional[float] = None
    preview_base64: Optional[str] = None


class AudioVideoSyncReport(BaseModel):
    has_audio: bool
    sync_status: Literal["synchronized", "desynchronized", "not_applicable", "unavailable"]
    correlation_score: Optional[float] = None
    estimated_offset_ms: Optional[float] = None
    explanation: str


class VideoAnalysisResult(BaseModel):
    id: str
    media_type: Literal["video"] = "video"
    status: Literal["queued", "processing", "completed", "failed"] = "completed"
    filename: str
    file_sha256: str
    duration_sec: float = 0.0
    fps: float = 0.0
    resolution: str = ""
    frames_analyzed: int = 0
    prediction: VideoVerdict = "Inconclusive"
    confidence_score: float = Field(default=0.0, ge=0.0, le=100.0)
    explanation: str = ""
    indicators: List[DetectionIndicator] = Field(default_factory=list)
    suspicious_timestamps: List[SuspiciousTimestamp] = Field(default_factory=list)
    frame_timeline: List[Dict[str, Any]] = Field(default_factory=list)
    audio_video_sync: Optional[AudioVideoSyncReport] = None
    limitations: List[str] = Field(default_factory=list)
    processing_info: Optional[ProcessingInfo] = None


class LivenessChallengeItem(BaseModel):
    step: int
    code: Literal["TURN_LEFT", "TURN_RIGHT", "BLINK_TWICE", "SMILE", "LOOK_STRAIGHT"]
    instruction_en: str
    instruction_hi: str
    completed: bool = False


class LivenessStartRequest(BaseModel):
    consent_granted: bool
    num_challenges: int = Field(default=3, ge=2, le=5)


class LivenessStartResponse(BaseModel):
    session_id: str
    status: Literal["active"]
    expires_at: datetime
    ttl_seconds: int
    challenges: List[LivenessChallengeItem]
    disclaimer: str


class LivenessEvaluateRequest(BaseModel):
    session_id: str
    frame_base64: str


class LivenessAttemptLog(BaseModel):
    timestamp_utc: str
    step_index: int
    challenge_code: str
    passed_step: bool
    metrics: Dict[str, Any]
    note: str


class LivenessEvaluateResponse(BaseModel):
    session_id: str
    status: Literal["active", "passed", "failed", "expired"]
    current_step_index: int
    total_steps: int
    step_passed: bool
    confidence_score: float = Field(ge=0.0, le=100.0)
    metrics: Dict[str, Any] = Field(default_factory=dict)
    feedback_en: str
    feedback_hi: str
    challenges: List[LivenessChallengeItem]
    attempt_logs: List[LivenessAttemptLog]
    report_id: Optional[str] = None
    disclaimer: str


class VoiceQueryRequest(BaseModel):
    text: str
    language: Literal["auto", "en", "hi"] = "auto"
    latest_report_id: Optional[str] = None
    current_route: Optional[str] = None


class VoiceQueryResponse(BaseModel):
    language: Literal["en", "hi"]
    intent: str
    action: Optional[Literal["navigate", "trigger_upload", "trigger_analyze", "start_liveness", "explain_report", "none"]] = "none"
    target_route: Optional[str] = None
    reply_text: str
    speech_lang_code: Literal["en-IN", "hi-IN"]
    suggested_prompts: List[str] = Field(default_factory=list)


class ReportSummaryItem(BaseModel):
    id: str
    media_type: str
    status: str
    filename: str
    prediction: str
    confidence_score: float
    processing_ms: int
    created_at: datetime
