"""Image verification pipeline combining Metadata/C2PA, Hugging Face ViT model, and Visual Forensics."""

import io
import os
import threading
import time
from datetime import datetime, timezone
from typing import List, Optional, Tuple
from PIL import Image

from app.ai.forensics import generate_forensic_heatmap
from app.ai.metadata import analyze_image_metadata
from app.core.config import get_settings
from app.schemas.verification import (
    DetectionIndicator,
    ImageAnalysisResult,
    ImageVerdict,
    ModelPredictionDetail,
    ProcessingInfo,
)

_MODEL_LOCK = threading.Lock()
_IMAGE_PIPELINE = None
_MODEL_LOAD_ERROR: Optional[str] = None
_MODEL_ATTEMPTED = False


def get_image_classifier():
    """Lazily load the Hugging Face PyTorch image AI-detector pipeline."""
    global _IMAGE_PIPELINE, _MODEL_LOAD_ERROR, _MODEL_ATTEMPTED
    settings = get_settings()

    if not settings.ENABLE_HF_MODELS:
        return None, "Hugging Face model inference disabled via ENABLE_HF_MODELS=false."

    with _MODEL_LOCK:
        if _IMAGE_PIPELINE is not None:
            return _IMAGE_PIPELINE, None
        if _MODEL_ATTEMPTED and _MODEL_LOAD_ERROR:
            return None, _MODEL_LOAD_ERROR

        _MODEL_ATTEMPTED = True
        try:
            os.environ.setdefault("HF_HOME", settings.HF_HOME)
            from transformers import pipeline  # type: ignore

            _IMAGE_PIPELINE = pipeline(
                "image-classification",
                model=settings.HF_IMAGE_DETECTOR_MODEL,
                device=-1,  # CPU-safe by default; uses PyTorch
            )
            return _IMAGE_PIPELINE, None
        except Exception as exc:
            _MODEL_LOAD_ERROR = f"Model '{settings.HF_IMAGE_DETECTOR_MODEL}' unavailable: {exc}"
            return None, _MODEL_LOAD_ERROR


def run_hf_image_inference(raw_bytes: bytes) -> ModelPredictionDetail:
    """Run pretrained ViT model and extract calibrated AI-generated probability."""
    settings = get_settings()
    clf, err = get_image_classifier()
    if clf is None:
        return ModelPredictionDetail(
            model_id=settings.HF_IMAGE_DETECTOR_MODEL,
            available=False,
            mode="inconclusive_unavailable",
            raw_label=None,
            ai_probability=None,
            note=err or "AI detection model could not be loaded.",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            rgb = img.convert("RGB")
            outputs = clf(rgb)

        ai_prob = 0.0
        top_label = outputs[0]["label"] if outputs else "unknown"
        for item in outputs:
            lbl = str(item.get("label", "")).lower()
            score = float(item.get("score", 0.0))
            if any(k in lbl for k in ("artificial", "ai", "fake", "generated", "synthetic")):
                ai_prob = max(ai_prob, score)
            elif any(k in lbl for k in ("human", "real", "authentic")):
                # If only real score is checked, complement gives AI probability
                if ai_prob == 0.0:
                    ai_prob = max(0.0, 1.0 - score)

        return ModelPredictionDetail(
            model_id=settings.HF_IMAGE_DETECTOR_MODEL,
            available=True,
            mode="huggingface_vit",
            raw_label=top_label,
            ai_probability=round(ai_prob, 4),
            note="Pretrained Vision Transformer (ViT) AI-vs-Human classification executed successfully.",
        )
    except Exception as exc:
        return ModelPredictionDetail(
            model_id=settings.HF_IMAGE_DETECTOR_MODEL,
            available=False,
            mode="inconclusive_unavailable",
            raw_label=None,
            ai_probability=None,
            note=f"Model inference failed: {exc}",
        )


def _calibrate_verdict(
    ai_prob: Optional[float],
    model_available: bool,
    ela_score: float,
    noise_score: float,
    fft_score: float,
    face_mismatch: float,
    has_exif: bool,
    has_camera_info: bool,
    c2pa_detected: bool,
    ai_signature: Optional[str],
    editing_software: Optional[str],
) -> Tuple[ImageVerdict, float, str]:
    """
    Combine evidence safely:
    - Never classify as Likely Authentic purely because no manipulation was found.
    - Return Inconclusive if model is unavailable (unless explicit AI metadata signature exists) or signals conflict.
    """
    manipulation_signal = 0.45 * ela_score + 0.35 * noise_score + 0.20 * face_mismatch

    # 1. Explicit AI generator metadata found
    if ai_signature:
        conf = max(84.0, (ai_prob or 0.75) * 100.0)
        return (
            "Potentially AI Generated",
            round(min(97.0, conf), 1),
            f"Metadata contains an explicit AI generator signature ({ai_signature}), strongly indicating synthetic origin.",
        )

    # 2. Model unavailable -> must NOT invent a result
    if not model_available or ai_prob is None:
        if manipulation_signal >= 0.58 and editing_software:
            return (
                "Potentially Manipulated",
                round(min(78.0, 50.0 + manipulation_signal * 35.0), 1),
                f"AI ViT classifier is currently offline, but forensic residuals (ELA={ela_score:.2f}, noise={noise_score:.2f}) and editing trace ({editing_software}) indicate potential manipulation.",
            )
        return (
            "Inconclusive",
            round(max(20.0, min(48.0, 35.0 + manipulation_signal * 15.0)), 1),
            "Primary neural AI-detection model is unavailable or could not be loaded; visual artifacts alone cannot verify authenticity.",
        )

    # 3. Strong AI-generated prediction
    if ai_prob >= 0.72 or (ai_prob >= 0.58 and fft_score >= 0.45):
        conf = min(96.5, max(64.0, ai_prob * 100.0 + fft_score * 8.0))
        return (
            "Potentially AI Generated",
            round(conf, 1),
            f"Vision Transformer model assigned {ai_prob*100:.1f}% AI-generation likelihood, corroborated by spectral/texture patterns.",
        )

    # 4. Localized manipulation / splicing indicators
    if (manipulation_signal >= 0.48 and ela_score >= 0.42) or (editing_software and manipulation_signal >= 0.38):
        conf = min(90.0, 52.0 + manipulation_signal * 45.0)
        reason_extra = f" alongside editing software metadata ({editing_software})" if editing_software else ""
        return (
            "Potentially Manipulated",
            round(conf, 1),
            f"Localized compression and noise-variance anomalies (ELA={ela_score:.2f}, noise={noise_score:.2f}){reason_extra} suggest potential post-capture editing or splicing.",
        )

    # 5. Authentic classification requires BOTH low AI/manipulation scores AND positive authenticity signals
    positive_provenance = has_camera_info or c2pa_detected or (has_exif and not editing_software)
    if ai_prob <= 0.25 and manipulation_signal < 0.36 and fft_score < 0.45 and positive_provenance:
        provenance_bonus = 8.0 if c2pa_detected else (5.0 if has_camera_info else 2.0)
        conf = min(93.0, (1.0 - ai_prob) * 84.0 + provenance_bonus - manipulation_signal * 10.0)
        return (
            "Likely Authentic",
            round(max(62.0, conf), 1),
            "Low AI-generation probability, consistent spatial noise/ELA residuals, and intact camera/provenance metadata align with an authentic capture (not a guarantee).",
        )

    # 6. Stripped metadata with low AI score -> refuse to falsely certify authenticity
    if ai_prob <= 0.25 and manipulation_signal < 0.36 and not positive_provenance:
        return (
            "Inconclusive",
            round(min(58.0, (1.0 - ai_prob) * 55.0), 1),
            "No AI patterns or tampering hotspots were detected, but camera EXIF and C2PA provenance metadata are absent (common in re-saved/social media images), so authenticity cannot be confirmed.",
        )

    # 7. Ambiguous mid-band
    return (
        "Inconclusive",
        round(max(35.0, min(60.0, 50.0 + abs(0.5 - ai_prob) * 20.0)), 1),
        f"Signals are mixed or borderline (AI probability={ai_prob*100:.1f}%, ELA={ela_score:.2f}, noise={noise_score:.2f}); human/expert review recommended.",
    )


def analyze_image(
    raw_bytes: bytes,
    filename: str,
    detected_format: str,
    sha256_hex: str,
    record_id: str,
    saved_by_user: bool = False,
) -> ImageAnalysisResult:
    """Execute the full Image Verification Pipeline."""
    t0 = time.perf_counter()

    # Step 1: Metadata & C2PA Provenance
    provenance, editing_software = analyze_image_metadata(raw_bytes)

    # Step 2: AI Detection Model (Hugging Face ViT)
    model_detail = run_hf_image_inference(raw_bytes)

    # Step 3: Visual Artifact & Forensic Heatmap Analysis
    heatmap_data, extra = generate_forensic_heatmap(raw_bytes)

    # Step 4: Calibrated Verdict Fusion
    has_camera_info = bool(provenance.camera_make or provenance.camera_model)
    verdict, confidence, explanation = _calibrate_verdict(
        ai_prob=model_detail.ai_probability,
        model_available=model_detail.available,
        ela_score=heatmap_data.ela_mean_score,
        noise_score=heatmap_data.noise_inconsistency_score,
        fft_score=heatmap_data.high_freq_anomaly_score,
        face_mismatch=extra["face_bg_mismatch"],
        has_exif=provenance.has_exif,
        has_camera_info=has_camera_info,
        c2pa_detected=provenance.c2pa_detected,
        ai_signature=provenance.ai_software_signature,
        editing_software=editing_software,
    )

    indicators: List[DetectionIndicator] = [
        DetectionIndicator(
            name="Neural AI-Image Classifier",
            category="model",
            severity=(
                "high"
                if (model_detail.ai_probability or 0) >= 0.7
                else "medium"
                if (model_detail.ai_probability or 0) >= 0.4
                else "info"
            ),
            score=model_detail.ai_probability,
            summary=(
                f"AI-generation score: {model_detail.ai_probability*100:.1f}% ({model_detail.raw_label})"
                if model_detail.available and model_detail.ai_probability is not None
                else "Model offline / unavailable"
            ),
            details=model_detail.note,
        ),
        DetectionIndicator(
            name="Error Level Analysis (ELA)",
            category="forensic",
            severity="high" if heatmap_data.ela_mean_score >= 0.55 else "medium" if heatmap_data.ela_mean_score >= 0.35 else "low",
            score=heatmap_data.ela_mean_score,
            summary=f"Compression residual spread: {heatmap_data.ela_mean_score*100:.0f}%",
            details="Detects regions recompressed at different rates than surrounding pixels.",
        ),
        DetectionIndicator(
            name="Spatial Noise Variance",
            category="forensic",
            severity="high" if heatmap_data.noise_inconsistency_score >= 0.55 else "medium" if heatmap_data.noise_inconsistency_score >= 0.35 else "low",
            score=heatmap_data.noise_inconsistency_score,
            summary=f"Noise inconsistency index: {heatmap_data.noise_inconsistency_score*100:.0f}%",
            details="Compares sensor shot-noise uniformity across 8x8 spatial blocks.",
        ),
        DetectionIndicator(
            name="2D FFT Frequency Spectrum",
            category="forensic",
            severity="medium" if heatmap_data.high_freq_anomaly_score >= 0.45 else "low",
            score=heatmap_data.high_freq_anomaly_score,
            summary=f"Spectral anomaly index: {heatmap_data.high_freq_anomaly_score*100:.0f}%",
            details="Inspects high-frequency domain for periodic upsampling grids or over-smoothing.",
        ),
        DetectionIndicator(
            name="Digital Provenance & C2PA Check",
            category="provenance",
            severity="info" if provenance.c2pa_detected else "low",
            score=1.0 if provenance.c2pa_detected else 0.0,
            summary=provenance.c2pa_status,
            details=f"EXIF present: {provenance.has_exif}. Camera: {provenance.camera_make or 'N/A'} {provenance.camera_model or ''}".strip(),
        ),
    ]

    if extra["face_count"] > 0:
        indicators.append(
            DetectionIndicator(
                name="Facial vs Background Noise Consistency",
                category="forensic",
                severity="high" if extra["face_bg_mismatch"] >= 0.45 else "low",
                score=extra["face_bg_mismatch"],
                summary=f"Detected {extra['face_count']} face(s); face-background residual delta {extra['face_bg_mismatch']*100:.0f}%",
                details="Checks whether facial skin texture noise matches the surrounding scene.",
            )
        )

    limitations = [
        "No AI or forensic tool can guarantee 100% image authenticity.",
        "Social media re-encoding (WhatsApp, Instagram, X) strips EXIF/C2PA metadata and alters JPEG ELA residuals.",
        "Modern diffusion models or heavy post-processing filters can evade single-model detectors.",
    ]

    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    return ImageAnalysisResult(
        id=record_id,
        filename=filename,
        file_sha256=sha256_hex,
        width=extra["width"],
        height=extra["height"],
        format=detected_format.upper(),
        prediction=verdict,
        confidence_score=confidence,
        explanation=explanation,
        indicators=indicators,
        provenance=provenance,
        model_prediction=model_detail,
        forensic_heatmap=heatmap_data,
        limitations=limitations,
        processing_info=ProcessingInfo(
            pipeline="Validation -> Metadata/C2PA -> HF ViT -> ELA/Noise/FFT Heatmap -> Calibrated Fusion",
            processing_ms=elapsed_ms,
            auto_deleted_temp_media=True,
            saved_to_history=saved_by_user,
            timestamp_utc=datetime.now(timezone.utc),
        ),
    )
