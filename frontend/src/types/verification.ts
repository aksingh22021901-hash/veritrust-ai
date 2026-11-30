export type ImageVerdict =
  | 'Likely Authentic'
  | 'Potentially AI Generated'
  | 'Potentially Manipulated'
  | 'Inconclusive';

export type VideoVerdict =
  | 'Likely Authentic'
  | 'Potentially Deepfake / Manipulated'
  | 'Potentially AI Generated'
  | 'Inconclusive';

export interface DetectionIndicator {
  name: string;
  category: 'model' | 'metadata' | 'provenance' | 'forensic' | 'temporal' | 'audio_sync' | 'liveness';
  severity: 'low' | 'medium' | 'high' | 'info';
  score?: number | null;
  summary: string;
  details?: string | null;
}

export interface ProvenanceReport {
  has_exif: boolean;
  camera_make?: string | null;
  camera_model?: string | null;
  software?: string | null;
  ai_software_signature?: string | null;
  c2pa_detected: boolean;
  c2pa_status: string;
  metadata_tags: Record<string, unknown>;
}

export interface ModelPredictionDetail {
  model_id: string;
  available: boolean;
  mode: 'huggingface_vit' | 'inconclusive_unavailable';
  raw_label?: string | null;
  ai_probability?: number | null;
  note: string;
}

export interface ProcessingInfo {
  pipeline: string;
  processing_ms: number;
  auto_deleted_temp_media: boolean;
  saved_to_history: boolean;
  timestamp_utc: string;
}

export interface SuspiciousRegion {
  x_pct: number;
  y_pct: number;
  w_pct: number;
  h_pct: number;
  intensity: number;
  note: string;
}

export interface ForensicHeatmapData {
  available: boolean;
  heatmap_base64?: string | null;
  overlay_base64?: string | null;
  ela_mean_score: number;
  noise_inconsistency_score: number;
  high_freq_anomaly_score: number;
  suspicious_regions: SuspiciousRegion[];
  explanation: string;
}

export interface ImageAnalysisResult {
  id: string;
  media_type: 'image';
  filename: string;
  file_sha256: string;
  width: number;
  height: number;
  format: string;
  prediction: ImageVerdict;
  confidence_score: number;
  explanation: string;
  indicators: DetectionIndicator[];
  provenance: ProvenanceReport;
  model_prediction: ModelPredictionDetail;
  forensic_heatmap: ForensicHeatmapData;
  limitations: string[];
  processing_info: ProcessingInfo;
}

export interface SuspiciousTimestamp {
  timestamp_sec: number;
  frame_index: number;
  anomaly_score: number;
  reason: string;
  deepfake_probability?: number | null;
  preview_base64?: string | null;
}

export interface FrameTimelinePoint {
  frame_index: number;
  timestamp_sec: number;
  face_detected: boolean;
  deepfake_probability?: number | null;
  temporal_anomaly: number;
  combined_anomaly: number;
  suspicious: boolean;
}

export interface AudioVideoSyncReport {
  has_audio: boolean;
  sync_status: 'synchronized' | 'desynchronized' | 'not_applicable' | 'unavailable';
  correlation_score?: number | null;
  estimated_offset_ms?: number | null;
  explanation: string;
}

export interface VideoAnalysisResult {
  id: string;
  media_type: 'video';
  status: 'queued' | 'processing' | 'completed' | 'failed';
  filename: string;
  file_sha256: string;
  duration_sec: number;
  fps: number;
  resolution: string;
  frames_analyzed: number;
  prediction: VideoVerdict;
  confidence_score: number;
  explanation: string;
  indicators: DetectionIndicator[];
  suspicious_timestamps: SuspiciousTimestamp[];
  frame_timeline: FrameTimelinePoint[];
  audio_video_sync?: AudioVideoSyncReport | null;
  limitations: string[];
  processing_info?: ProcessingInfo | null;
}

export interface LivenessChallengeItem {
  step: number;
  code: 'TURN_LEFT' | 'TURN_RIGHT' | 'BLINK_TWICE' | 'SMILE' | 'LOOK_STRAIGHT';
  instruction_en: string;
  instruction_hi: string;
  completed: boolean;
}

export interface LivenessStartResponse {
  session_id: string;
  status: 'active';
  expires_at: string;
  ttl_seconds: number;
  challenges: LivenessChallengeItem[];
  disclaimer: string;
}

export interface LivenessAttemptLog {
  timestamp_utc: string;
  step_index: number;
  challenge_code: string;
  passed_step: boolean;
  metrics: Record<string, unknown>;
  note: string;
}

export interface LivenessEvaluateResponse {
  session_id: string;
  status: 'active' | 'passed' | 'failed' | 'expired';
  current_step_index: number;
  total_steps: number;
  step_passed: boolean;
  confidence_score: number;
  metrics: Record<string, unknown>;
  feedback_en: string;
  feedback_hi: string;
  challenges: LivenessChallengeItem[];
  attempt_logs: LivenessAttemptLog[];
  report_id?: string | null;
  disclaimer: string;
}

export interface VoiceQueryResponse {
  language: 'en' | 'hi';
  intent: string;
  action: 'navigate' | 'trigger_upload' | 'trigger_analyze' | 'start_liveness' | 'explain_report' | 'none';
  target_route?: string | null;
  reply_text: string;
  speech_lang_code: 'en-IN' | 'hi-IN';
  suggested_prompts: string[];
}

export interface ReportSummaryItem {
  id: string;
  media_type: 'image' | 'video' | 'liveness';
  status: string;
  filename: string;
  prediction: string;
  confidence_score: number;
  processing_ms: number;
  created_at: string;
}

export interface HealthStatus {
  status: string;
  app: string;
  version: string;
  database_backend: string;
  celery_enabled: boolean;
  ffmpeg_available: boolean;
  ffprobe_available: boolean;
  hf_models_enabled: boolean;
  hf_image_model: string;
  hf_deepfake_model: string;
  mediapipe_installed: boolean;
  torch_installed: boolean;
}
