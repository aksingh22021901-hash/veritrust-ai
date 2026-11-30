"""Video deepfake verification pipeline: FFmpeg extraction, frame analysis, temporal checks, and AV sync."""

import base64
import json
import os
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np
from PIL import Image

from app.ai.audio_sync import analyze_audio_video_sync, find_ffmpeg_binary
from app.core.config import get_settings
from app.schemas.verification import (
    DetectionIndicator,
    ProcessingInfo,
    SuspiciousTimestamp,
    VideoAnalysisResult,
    VideoVerdict,
)

_VID_MODEL_LOCK = threading.Lock()
_VID_PIPELINE = None
_VID_MODEL_ERR: Optional[str] = None
_VID_ATTEMPTED = False


def get_deepfake_frame_classifier():
    """Lazily load Hugging Face deepfake face classification model."""
    global _VID_PIPELINE, _VID_MODEL_ERR, _VID_ATTEMPTED
    settings = get_settings()
    if not settings.ENABLE_HF_MODELS:
        return None, "Hugging Face models disabled via configuration."

    with _VID_MODEL_LOCK:
        if _VID_PIPELINE is not None:
            return _VID_PIPELINE, None
        if _VID_ATTEMPTED and _VID_MODEL_ERR:
            return None, _VID_MODEL_ERR

        _VID_ATTEMPTED = True
        try:
            os.environ.setdefault("HF_HOME", settings.HF_HOME)
            from transformers import pipeline  # type: ignore

            _VID_PIPELINE = pipeline(
                "image-classification",
                model=settings.HF_DEEPFAKE_FACE_MODEL,
                device=-1,
            )
            return _VID_PIPELINE, None
        except Exception as exc:
            _VID_MODEL_ERR = f"Deepfake model '{settings.HF_DEEPFAKE_FACE_MODEL}' unavailable: {exc}"
            return None, _VID_MODEL_ERR


def probe_video_metadata(video_path: Path) -> Dict[str, Any]:
    """Use ffprobe (with OpenCV fallback) to read duration, FPS, and resolution."""
    ffprobe_bin = find_ffmpeg_binary("ffprobe")
    if ffprobe_bin:
        cmd = [
            ffprobe_bin,
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(video_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if proc.returncode == 0 and proc.stdout:
            try:
                info = json.loads(proc.stdout)
                vstream = next(
                    (s for s in info.get("streams", []) if s.get("codec_type") == "video"),
                    None,
                )
                if vstream:
                    duration = float(info.get("format", {}).get("duration") or vstream.get("duration") or 0.0)
                    r_fps = vstream.get("r_frame_rate", "25/1")
                    num, den = (r_fps.split("/") + ["1"])[:2]
                    fps = float(num) / max(float(den), 1.0)
                    return {
                        "duration_sec": round(duration, 2),
                        "fps": round(fps, 2),
                        "width": int(vstream.get("width", 0)),
                        "height": int(vstream.get("height", 0)),
                    }
            except Exception:
                pass

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {"duration_sec": 0.0, "fps": 0.0, "width": 0, "height": 0}
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    frame_count = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    return {
        "duration_sec": round(frame_count / max(fps, 1.0), 2),
        "fps": round(fps, 2),
        "width": w,
        "height": h,
    }


def extract_frames_ffmpeg(
    video_path: Path,
    job_dir: Path,
    duration_sec: float,
    max_frames: int = 16,
) -> Tuple[List[Tuple[float, Path]], str]:
    """Extract evenly spaced PNG frames using FFmpeg; returns list of (timestamp_sec, path)."""
    frames_dir = job_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_bin = find_ffmpeg_binary("ffmpeg")

    effective_dur = max(duration_sec, 1.0)
    target_fps = min(2.0, max(0.25, max_frames / effective_dur))

    if ffmpeg_bin:
        pattern = str(frames_dir / "frame_%04d.png")
        cmd = [
            ffmpeg_bin,
            "-y",
            "-i",
            str(video_path),
            "-vf",
            f"fps={target_fps:.4f},scale='min(720,iw)':-2",
            "-frames:v",
            str(max_frames),
            pattern,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        paths = sorted(frames_dir.glob("frame_*.png"))
        if proc.returncode == 0 and paths:
            step_sec = effective_dur / max(len(paths), 1)
            return [(round(i * step_sec, 2), p) for i, p in enumerate(paths)], "ffmpeg"

    # Fallback via OpenCV VideoCapture only if FFmpeg fails
    cap = cv2.VideoCapture(str(video_path))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
    results: List[Tuple[float, Path]] = []
    if total > 0:
        indices = np.linspace(0, max(0, total - 1), num=min(max_frames, total), dtype=int)
        for out_i, f_idx in enumerate(indices):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(f_idx))
            ok, frame = cap.read()
            if not ok:
                continue
            out_p = frames_dir / f"frame_{out_i+1:04d}.png"
            cv2.imwrite(str(out_p), frame)
            results.append((round(float(f_idx) / max(fps, 1.0), 2), out_p))
    cap.release()
    return results, "opencv_fallback"


def _encode_thumb_b64(bgr: np.ndarray) -> str:
    h, w = bgr.shape[:2]
    scale = min(1.0, 320.0 / max(w, h))
    resized = cv2.resize(bgr, (max(64, int(w * scale)), max(64, int(h * scale))))
    ok, buf = cv2.imencode(".jpg", resized, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    return base64.b64encode(buf.tobytes()).decode("ascii") if ok else ""


def _estimate_mouth_open_proxy(face_bgr: np.ndarray) -> float:
    """Measure lower-face mouth ROI vertical gradient activity as lip-aperture proxy when mesh is absent."""
    fh, fw = face_bgr.shape[:2]
    mouth_roi = face_bgr[int(fh * 0.60) : int(fh * 0.90), int(fw * 0.25) : int(fw * 0.75)]
    if mouth_roi.size == 0:
        return 0.0
    gray = cv2.cvtColor(mouth_roi, cv2.COLOR_BGR2GRAY)
    dark_ratio = float(np.mean(gray < np.percentile(gray, 25)))
    sobel_y = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
    return float(np.mean(sobel_y)) * (1.0 + dark_ratio)


def analyze_video(
    video_path: Path,
    job_dir: Path,
    filename: str,
    sha256_hex: str,
    record_id: str,
    saved_by_user: bool = False,
) -> VideoAnalysisResult:
    """Execute the full Video Verification Pipeline."""
    t0 = time.perf_counter()
    meta = probe_video_metadata(video_path)
    frames, extractor_mode = extract_frames_ffmpeg(video_path, job_dir, meta["duration_sec"], max_frames=16)

    if not frames:
        return VideoAnalysisResult(
            id=record_id,
            status="failed",
            filename=filename,
            file_sha256=sha256_hex,
            prediction="Inconclusive",
            confidence_score=0.0,
            explanation="Could not extract readable video frames from the uploaded file.",
            limitations=["Video codec may be corrupted or unsupported."],
        )

    clf, clf_err = get_deepfake_frame_classifier()
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(cascade_path)

    frame_timeline: List[Dict[str, Any]] = []
    suspicious_timestamps: List[SuspiciousTimestamp] = []
    lip_apertures: List[Optional[float]] = []
    frame_timestamps: List[float] = []

    prev_face_box: Optional[Tuple[int, int, int, int]] = None
    prev_face_ts: Optional[float] = None
    prev_face_hist: Optional[np.ndarray] = None
    prev_lap_var: Optional[float] = None

    df_probs: List[float] = []
    temporal_spikes: List[float] = []

    img_h, img_w = 0, 0
    for idx, (ts, fpath) in enumerate(frames):
        bgr = cv2.imread(str(fpath))
        if bgr is None:
            continue
        img_h, img_w = bgr.shape[:2]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        frame_timestamps.append(ts)

        # Detect primary face
        faces = []
        if not face_cascade.empty():
            faces = face_cascade.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(48, 48))

        face_detected = len(faces) > 0
        temporal_anomaly = 0.0
        face_crop_pil: Optional[Image.Image] = None

        if face_detected:
            fx, fy, fw, fh = sorted(faces, key=lambda b: b[2] * b[3], reverse=True)[0]
            face_bgr = bgr[fy : fy + fh, fx : fx + fw]
            # Pad crop by +45% so head/hair/neck context matches deepfake portrait classifiers
            pad_w, pad_h = int(fw * 0.45), int(fh * 0.45)
            px0, py0 = max(0, fx - pad_w), max(0, fy - pad_h)
            px1, py1 = min(img_w, fx + fw + pad_w), min(img_h, fy + fh + pad_h)
            padded_face_bgr = bgr[py0:py1, px0:px1]
            face_crop_pil = Image.fromarray(cv2.cvtColor(padded_face_bgr, cv2.COLOR_BGR2RGB))
            lip_apertures.append(_estimate_mouth_open_proxy(face_bgr))

            # Face sharpness & histogram stability across closely-spaced frames
            face_gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
            lap_var = float(cv2.Laplacian(face_gray, cv2.CV_64F).var())
            hsv_face = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv_face], [0, 1], None, [16, 16], [0, 180, 0, 256])
            cv2.normalize(hist, hist)

            if (
                prev_face_box is not None
                and prev_face_ts is not None
                and prev_face_hist is not None
                and prev_lap_var is not None
                and (ts - prev_face_ts) <= 2.2
            ):
                px, py, pw, ph = prev_face_box
                center_shift = np.hypot((fx + fw / 2) - (px + pw / 2), (fy + fh / 2) - (py + ph / 2)) / max(fw, 1)
                # Ignore abrupt scene cuts where face moved across >60% of frame width
                if center_shift < 1.2:
                    hist_diff = float(cv2.compareHist(prev_face_hist, hist, cv2.HISTCMP_BHATTACHARYYA))
                    sharp_jump = abs(lap_var - prev_lap_var) / max(prev_lap_var, 25.0)
                    temporal_anomaly = min(
                        1.0,
                        0.45 * hist_diff + 0.35 * min(1.0, sharp_jump) + 0.20 * min(1.0, center_shift),
                    )

            prev_face_box = (int(fx), int(fy), int(fw), int(fh))
            prev_face_ts = ts
            prev_face_hist = hist
            prev_lap_var = lap_var
        else:
            lip_apertures.append(None)

        temporal_spikes.append(temporal_anomaly)

        # Frame-level deepfake inference (blend padded head crop + full frame to prevent tight-crop false positives)
        df_prob: Optional[float] = None
        if clf is not None:
            full_img = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            try:
                from app.ai.image_detector import _parse_ai_probability

                full_prob, _ = _parse_ai_probability(clf(full_img))
                if face_crop_pil is not None:
                    crop_prob, _ = _parse_ai_probability(clf(face_crop_pil))
                    df_prob = round(0.55 * crop_prob + 0.45 * full_prob, 4)
                else:
                    df_prob = round(full_prob, 4)
                df_probs.append(df_prob)
            except Exception:
                df_prob = None

        combined_anomaly = round(
            (0.65 * df_prob + 0.35 * temporal_anomaly) if df_prob is not None else temporal_anomaly,
            3,
        )
        is_suspicious = (df_prob is not None and df_prob >= 0.58) or (temporal_anomaly >= 0.48) or (combined_anomaly >= 0.55)

        frame_timeline.append(
            {
                "frame_index": idx,
                "timestamp_sec": ts,
                "face_detected": face_detected,
                "deepfake_probability": df_prob,
                "temporal_anomaly": round(temporal_anomaly, 3),
                "combined_anomaly": combined_anomaly,
                "suspicious": is_suspicious,
            }
        )

        if is_suspicious and len(suspicious_timestamps) < 8:
            reasons = []
            if df_prob is not None and df_prob >= 0.58:
                reasons.append(f"deepfake classifier score {df_prob*100:.0f}%")
            if temporal_anomaly >= 0.48:
                reasons.append(f"inter-frame facial/color flicker ({temporal_anomaly*100:.0f}%)")
            suspicious_timestamps.append(
                SuspiciousTimestamp(
                    timestamp_sec=ts,
                    frame_index=idx,
                    anomaly_score=combined_anomaly,
                    reason=", ".join(reasons) or "Elevated anomaly threshold",
                    deepfake_probability=df_prob,
                    preview_base64=_encode_thumb_b64(bgr),
                )
            )

    # Audio-Video Sync
    av_sync = analyze_audio_video_sync(video_path, job_dir, frame_timestamps, lip_apertures)

    # Calibrated Verdict
    model_available = clf is not None and len(df_probs) > 0
    avg_df = float(np.mean(df_probs)) if df_probs else None
    max_df = float(np.max(df_probs)) if df_probs else None
    avg_temp = float(np.mean(temporal_spikes)) if temporal_spikes else 0.0

    verdict: VideoVerdict = "Inconclusive"
    confidence = 35.0
    explanation = ""

    if not model_available or avg_df is None:
        if av_sync.sync_status == "desynchronized" and avg_temp >= 0.40:
            verdict = "Potentially Deepfake / Manipulated"
            confidence = 68.0
            explanation = "Deepfake neural classifier is unavailable, but temporal flicker and audio-visual desynchronization indicate possible manipulation."
        else:
            verdict = "Inconclusive"
            confidence = round(min(48.0, 28.0 + avg_temp * 25.0), 1)
            explanation = f"Frame-level deepfake neural model unavailable ({clf_err}); temporal/AV checks alone are insufficient to verify authenticity."
    elif (avg_df >= 0.60 or (max_df is not None and max_df >= 0.78 and len(suspicious_timestamps) >= 2)):
        verdict = "Potentially Deepfake / Manipulated"
        confidence = round(min(95.0, max(64.0, (0.6 * avg_df + 0.4 * (max_df or avg_df)) * 100.0)), 1)
        explanation = f"Deepfake detector flagged {len(suspicious_timestamps)} suspicious frame(s) (avg fake score {avg_df*100:.1f}%, peak {(max_df or 0)*100:.1f}%)."
    elif av_sync.sync_status == "desynchronized" and avg_df >= 0.40:
        verdict = "Potentially Deepfake / Manipulated"
        confidence = round(min(84.0, 56.0 + avg_df * 30.0), 1)
        explanation = "Audio-visual lip-sync desynchronization combined with moderate frame-level manipulation scores."
    elif avg_df <= 0.25 and avg_temp < 0.35 and len(suspicious_timestamps) == 0 and av_sync.sync_status != "desynchronized":
        verdict = "Likely Authentic"
        confidence = round(min(90.0, (1.0 - avg_df) * 86.0), 1)
        explanation = "Sampled frames show low deepfake probability, stable temporal facial continuity, and no AV desynchronization (not a 100% guarantee)."
    else:
        verdict = "Inconclusive"
        confidence = round(max(38.0, min(59.0, 50.0 + abs(0.5 - avg_df) * 15.0)), 1)
        explanation = f"Mixed temporal or frame-level signals (avg deepfake score={avg_df*100:.1f}%, temporal flicker={avg_temp*100:.1f}%)."

    indicators = [
        DetectionIndicator(
            name="Frame-Level Deepfake Classifier",
            category="model",
            severity="high" if (avg_df or 0) >= 0.6 else "medium" if (avg_df or 0) >= 0.38 else "info",
            score=round(avg_df, 3) if avg_df is not None else None,
            summary=(
                f"Mean deepfake likelihood across {len(df_probs)} frames: {avg_df*100:.1f}% (peak {(max_df or 0)*100:.1f}%)"
                if model_available and avg_df is not None
                else "Deepfake neural model unavailable"
            ),
            details=clf_err or f"Evaluated using {get_settings().HF_DEEPFAKE_FACE_MODEL}",
        ),
        DetectionIndicator(
            name="Temporal Facial & Boundary Consistency",
            category="temporal",
            severity="high" if avg_temp >= 0.48 else "medium" if avg_temp >= 0.30 else "low",
            score=round(avg_temp, 3),
            summary=f"Inter-frame flicker/jitter index: {avg_temp*100:.0f}%",
            details="Tracks color histogram shifts, sharpness flicker, and bounding-box jitter across extracted frames.",
        ),
        DetectionIndicator(
            name="Audio-Video Lip Synchronization",
            category="audio_sync",
            severity="high" if av_sync.sync_status == "desynchronized" else "info",
            score=av_sync.correlation_score,
            summary=f"Status: {av_sync.sync_status}",
            details=av_sync.explanation,
        ),
    ]

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return VideoAnalysisResult(
        id=record_id,
        status="completed",
        filename=filename,
        file_sha256=sha256_hex,
        duration_sec=meta["duration_sec"],
        fps=meta["fps"],
        resolution=f"{meta['width']}x{meta['height']}",
        frames_analyzed=len(frame_timeline),
        prediction=verdict,
        confidence_score=confidence,
        explanation=explanation,
        indicators=indicators,
        suspicious_timestamps=suspicious_timestamps,
        frame_timeline=frame_timeline,
        audio_video_sync=av_sync,
        limitations=[
            "No AI system can guarantee 100% video authenticity.",
            "Sampling up to 16 frames may miss ultra-brief single-frame splices in long videos.",
            "Heavy video compression or off-screen voiceovers reduce audio-visual sync signal reliability.",
        ],
        processing_info=ProcessingInfo(
            pipeline=f"Upload -> {extractor_mode} Frame Extract -> Deepfake ViT -> Temporal -> AV Sync -> Report",
            processing_ms=elapsed_ms,
            auto_deleted_temp_media=True,
            saved_to_history=saved_by_user,
            timestamp_utc=datetime.now(timezone.utc),
        ),
    )
