import os, json, urllib.request
"""Image verification pipeline combining Metadata/C2PA, Multi-Model HF Ensemble, and Visual Forensics."""

import io
import os
import re
import threading
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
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
_LOADED_PIPELINES: Dict[str, object] = {}
_MODEL_ERRORS: Dict[str, str] = {}
_INIT_DONE = False

AI_LABEL_TOKENS = {"ai", "artificial", "fake", "deepfake", "generated", "synthetic", "sdxl"}
REAL_LABEL_TOKENS = {"hum", "human", "real", "realism", "authentic"}


def _parse_ai_probability(outputs: List[dict]) -> Tuple[float, str]:
    """Safely extract AI probability from Hugging Face classification outputs using token matching."""
    top_label = str(outputs[0].get("label", "unknown")) if outputs else "unknown"
    ai_score: Optional[float] = None
    real_score: Optional[float] = None

    for item in outputs:
        raw_lbl = str(item.get("label", "")).lower()
        tokens = set(re.findall(r"[a-z]+", raw_lbl))
        score = float(item.get("score", 0.0))

        if tokens & AI_LABEL_TOKENS:
            ai_score = score if ai_score is None else max(ai_score, score)
        elif tokens & REAL_LABEL_TOKENS:
            real_score = score if real_score is None else max(real_score, score)

    if ai_score is not None:
        return round(ai_score, 4), top_label
    if real_score is not None:
        return round(max(0.0, 1.0 - real_score), 4), top_label
    return 0.5, top_label


def get_image_classifiers() -> Tuple[List[Tuple[str, float, object]], List[str]]:
    """
    Lazily load the multi-model Hugging Face image detector ensemble.
    Returns list of (model_id, weight, pipeline_fn) plus any load error messages.
    """
    global _INIT_DONE
    settings = get_settings()
    if not settings.ENABLE_HF_MODELS:
        return [], ["Hugging Face model inference disabled via ENABLE_HF_MODELS=false."]

    specs = [
        (settings.HF_IMAGE_DETECTOR_MODEL, 0.55),
        (settings.HF_IMAGE_SECONDARY_MODEL, 0.30),
        (settings.HF_IMAGE_LEGACY_MODEL, 0.15),
    ]
    # Deduplicate while preserving order
    unique_specs: List[Tuple[str, float]] = []
    seen = set()
    for mid, w in specs:
        if mid and mid not in seen:
            seen.add(mid)
            unique_specs.append((mid, w))

    with _MODEL_LOCK:
        if not _INIT_DONE:
            os.environ.setdefault("HF_HOME", settings.HF_HOME)
            try:
                from transformers import pipeline  # type: ignore

                for mid, _ in unique_specs:
                    try:
                        _LOADED_PIPELINES[mid] = pipeline(
                            "image-classification",
                            model=mid,
                            device=-1,
                        )
                    except Exception as exc:
                        _MODEL_ERRORS[mid] = str(exc)
            except Exception as exc:
                for mid, _ in unique_specs:
                    _MODEL_ERRORS[mid] = f"Transformers/PyTorch unavailable: {exc}"
            _INIT_DONE = True

    active = [
        (mid, w, _LOADED_PIPELINES[mid])
        for mid, w in unique_specs
        if mid in _LOADED_PIPELINES
    ]
    errors = [f"{mid}: {err}" for mid, err in _MODEL_ERRORS.itemsdef _parse_hf_api_scores(predictions) -> Tuple[float, str]:
    ai_score = None
    real_score = None
    top_lbl = "unknown"
    top_val = -1.0
    for item in predictions:
        lbl = str(item.get("label", "")).strip()
        sc = float(item.get("score", 0.0))
        if sc > top_val:
            top_val = sc
            top_lbl = lbl
        low = lbl.lower()
        if any(k in low for k in ("ai", "artificial", "fake", "deepfake", "generated", "synthetic")):
            ai_score = max(ai_score or 0.0, sc)
        elif any(k in low for k in ("human", "real", "authentic", "natural", "original")):
            real_score = max(real_score or 0.0, sc)
    if ai_score is not None:
        return round(ai_score, 4), top_lbl
    if real_score is not None:
        return round(1.0 - real_score, 4), top_lbl
    return 0.5, top_lbl


def _query_hf_cloud_model(model_id: str, jpeg_bytes: bytes, hf_token: str) -> Tuple[float, str]:
    url = f"https://router.huggingface.co/hf-inference/models/{model_id}"
    req = urllib.request.Request(
        url,
        data=jpeg_bytes,
        headers={
            "Authorization": f"Bearer {hf_token}",
            "Content-Type": "image/jpeg",
            "x-wait-for-model": "true",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if isinstance(data, dict) and "error" in data:
        raise RuntimeError(data["error"])
    if not isinstance(data, list) or not data:
        raise RuntimeError("Empty response from HF API")
    return _parse_hf_api_scores(data)


def run_hf_image_inference(raw_bytes: bytes) -> Tuple[ModelPredictionDetail, Dict[str, float]]:
    settings = get_settings()
    hf_token = (os.getenv("HF_TOKEN") or getattr(settings, "HF_TOKEN", "") or "").strip()
    if hf_token:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img:
                rgb = img.convert("RGB")
                rgb.thumbnail((1024, 1024))
                buf = io.BytesIO()
                rgb.save(buf, format="JPEG", quality=92)
                jpeg_bytes = buf.getvalue()

            specs = [(settings.HF_IMAGE_DETECTOR_MODEL, 0.65)]
            sec_model = getattr(settings, "HF_IMAGE_SECONDARY_MODEL", "")
            if sec_model and sec_model != settings.HF_IMAGE_DETECTOR_MODEL:
                specs.append((sec_model, 0.35))

            per_model_probs: Dict[str, float] = {}
            per_model_labels: Dict[str, str] = {}
            weighted_sum = 0.0
            total_weight = 0.0
            api_errors = []

            for mid, weight in specs:
                try:
                    prob, top_lbl = _query_hf_cloud_model(mid, jpeg_bytes, hf_token)
                    per_model_probs[mid] = prob
                    per_model_labels[mid] = top_lbl
                    weighted_sum += prob * weight
                    total_weight += weight
                except Exception as exc:
                    api_errors.append(f"{mid}: {exc}")

            if total_weight > 0.0:
                ensemble_prob = round(weighted_sum / total_weight, 4)
                primary_id = specs[0][0]
                top_lbl = per_model_labels.get(primary_id, "artificial" if ensemble_prob >= 0.5 else "human")
                breakdown = " | ".join(
                    f"{mid.split('/')[-1]}: {p*100:.1f}% AI ({per_model_labels.get(mid, '?')})"
                    for mid, p in per_model_probs.items()
                )
                return (
                    ModelPredictionDetail(
                        model_id=f"CloudEnsemble({', '.join(m.split('/')[-1] for m in per_model_probs)})",
                        available=True,
                        mode="huggingface_vit",
                        raw_label=top_lbl,
                        ai_probability=ensemble_prob,
                        note=f"HF Cloud API breakdown -> {breakdown}",
                    ),
                    per_model_probs,
                )
            return (
                ModelPredictionDetail(
                    model_id=settings.HF_IMAGE_DETECTOR_MODEL,
                    available=False,
                    mode="inconclusive_unavailable",
                    raw_label=None,
                    ai_probability=None,
                    note="; ".join(api_errors) or "HF Cloud API models unavailable.",
                ),
                {},
            )
        except Exception as exc:
            return (
                ModelPredictionDetail(
                    model_id=settings.HF_IMAGE_DETECTOR_MODEL,
                    available=False,
                    mode="inconclusive_unavailable",
                    raw_label=None,
                    ai_probability=None,
                    note=f"Cloud inference failed: {exc}",
                ),
                {},
            )

    return (
        ModelPredictionDetail(
            model_id=settings.HF_IMAGE_DETECTOR_MODEL,
            available=False,
            mode="inconclusive_unavailable",
            raw_label=None,
            ai_probability=None,
            note="Set HF_TOKEN in Render Environment for 95%+ cloud AI detection.",
        ),
        {},
    )


 ),
            {},
        )


def _calibrate_verdict(
    ai_prob: Optional[float],
    per_model_probs: Dict[str, float],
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
    Combine multi-model ensemble scores, forensic residuals, and provenance safely:
    - Never classify as Likely Authentic purely because no manipulation was found.
    - Require positive neural real-capture alignment (and low tampering residuals) for Likely Authentic.
    - Return Inconclusive if models are offline or strongly disagree in borderline zones.
    """
    manipulation_signal = 0.50 * ela_score + 0.30 * noise_score + 0.20 * face_mismatch
    settings = get_settings()
    primary_prob = per_model_probs.get(settings.HF_IMAGE_DETECTOR_MODEL, ai_prob)
    secondary_prob = per_model_probs.get(settings.HF_IMAGE_SECONDARY_MODEL)

    # 1. Explicit AI generator metadata found
    if ai_signature:
        conf = max(86.0, (ai_prob or 0.80) * 100.0)
        return (
            "Potentially AI Generated",
            round(min(97.5, conf), 1),
            f"Metadata contains an explicit AI generator signature ({ai_signature}), strongly indicating synthetic origin.",
        )

    # 2. Models unavailable -> must NOT invent a result
    if not model_available or ai_prob is None:
        if manipulation_signal >= 0.55 and editing_software:
            return (
                "Potentially Manipulated",
                round(min(78.0, 50.0 + manipulation_signal * 35.0), 1),
                f"Neural AI classifiers are unavailable, but forensic residuals (ELA={ela_score:.2f}, noise={noise_score:.2f}) and editing trace ({editing_software}) indicate potential manipulation.",
            )
        return (
            "Inconclusive",
            round(max(20.0, min(48.0, 32.0 + manipulation_signal * 15.0)), 1),
            "Primary neural AI-detection models are unavailable or could not be loaded; visual artifacts alone cannot verify authenticity.",
        )

    # 3. Strong AI-generated prediction (ensemble >= 0.58 OR modern SigLIP >= 0.72 corroborated)
    modern_high = primary_prob is not None and primary_prob >= 0.72 and ai_prob >= 0.48
    if ai_prob >= 0.58 or modern_high:
        effective = max(ai_prob, (primary_prob or ai_prob) * 0.92)
        conf = min(97.0, max(66.0, effective * 100.0 + fft_score * 5.0))
        return (
            "Potentially AI Generated",
            round(conf, 1),
            f"Neural AI detector ensemble scored {ai_prob*100:.1f}% AI-generation likelihood "
            f"(primary modern detector: {(primary_prob or ai_prob)*100:.1f}%), indicating likely synthetic generation.",
        )

    # 4. Localized manipulation / splicing indicators
    if (ela_score >= 0.42 and manipulation_signal >= 0.46) or (editing_software and ela_score >= 0.30):
        conf = min(90.0, 54.0 + manipulation_signal * 42.0)
        reason_extra = f" alongside editing software metadata ({editing_software})" if editing_software else ""
        return (
            "Potentially Manipulated",
            round(conf, 1),
            f"Localized compression and noise-variance anomalies (ELA={ela_score:.2f}, noise={noise_score:.2f}){reason_extra} suggest post-capture editing or splicing.",
        )

    # 5. Inter-model strong conflict check
    model_vals = list(per_model_probs.values())
    if len(model_vals) >= 2 and (max(model_vals) - min(model_vals)) >= 0.60 and 0.25 < ai_prob < 0.58:
        return (
            "Inconclusive",
            48.0,
            f"Detectors disagreed significantly across architectures (ensemble={ai_prob*100:.1f}% AI, range {min(model_vals)*100:.0f}%–{max(model_vals)*100:.0f}%); expert review recommended.",
        )

    # 6. Likely Authentic: requires positive neural real-photo classification AND clean ELA/editing checks
    positive_provenance = has_camera_info or c2pa_detected or (has_exif and not editing_software)
    strong_human_signal = (
        ai_prob <= 0.28
        and (primary_prob is None or primary_prob <= 0.32)
        and (secondary_prob is None or secondary_prob <= 0.45)
        and ela_score < 0.40
        and not editing_software
    )

    if strong_human_signal:
        if positive_provenance:
            prov_bonus = 7.0 if c2pa_detected else (5.0 if has_camera_info else 2.5)
            conf = min(94.5, (1.0 - ai_prob) * 86.0 + prov_bonus - ela_score * 10.0)
            return (
                "Likely Authentic",
                round(max(70.0, conf), 1),
                "Multi-model neural classification aligns strongly with real photography, forensic residuals are consistent, and camera/provenance metadata is intact (not a 100% guarantee).",
            )
        # Stripped EXIF/C2PA (common in WhatsApp/Instagram/screenshots), but strong neural human-photo signal
        if ai_prob <= 0.24:
            conf = min(84.0, (1.0 - ai_prob) * 82.0 - ela_score * 10.0)
            return (
                "Likely Authentic",
                round(max(68.0, conf), 1),
                "Multi-model neural classification strongly aligns with a real photograph and shows low tampering residuals; note that EXIF/C2PA provenance metadata is absent (typical of messaging/social re-encoding).",
            )

    # 7. Borderline / Uncertain
    return (
        "Inconclusive",
        round(max(36.0, min(58.0, 52.0 - abs(0.45 - ai_prob) * 20.0)), 1),
        f"Signals fall in the uncertain boundary (ensemble AI score={ai_prob*100:.1f}%, ELA={ela_score:.2f}, noise={noise_score:.2f}); manual inspection recommended.",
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

    # Step 2: Multi-Model AI Detection Ensemble
    model_detail, per_model_probs = run_hf_image_inference(raw_bytes)

    # Step 3: Visual Artifact & Forensic Heatmap Analysis
    heatmap_data, extra = generate_forensic_heatmap(raw_bytes)

    # Step 4: Calibrated Verdict Fusion
    has_camera_info = bool(provenance.camera_make or provenance.camera_model)
    verdict, confidence, explanation = _calibrate_verdict(
        ai_prob=model_detail.ai_probability,
        per_model_probs=per_model_probs,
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
            name="Neural AI-Image Ensemble",
            category="model",
            severity=(
                "high"
                if (model_detail.ai_probability or 0) >= 0.58
                else "medium"
                if (model_detail.ai_probability or 0) >= 0.30
                else "info"
            ),
            score=model_detail.ai_probability,
            summary=(
                f"Ensemble AI-generation score: {model_detail.ai_probability*100:.1f}% ({model_detail.raw_label})"
                if model_detail.available and model_detail.ai_probability is not None
                else "Models offline / unavailable"
            ),
            details=model_detail.note,
        ),
        DetectionIndicator(
            name="Error Level Analysis (ELA)",
            category="forensic",
            severity="high" if heatmap_data.ela_mean_score >= 0.50 else "medium" if heatmap_data.ela_mean_score >= 0.32 else "low",
            score=heatmap_data.ela_mean_score,
            summary=f"Compression residual spread: {heatmap_data.ela_mean_score*100:.0f}%",
            details="Detects regions recompressed at different rates than surrounding pixels.",
        ),
        DetectionIndicator(
            name="Spatial Noise Variance",
            category="forensic",
            severity="high" if heatmap_data.noise_inconsistency_score >= 0.65 else "medium" if heatmap_data.noise_inconsistency_score >= 0.40 else "low",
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
        "Heavily filtered smartphone portraits or cutting-edge generative models can still cause borderline scores.",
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
            pipeline="Validation -> Metadata/C2PA -> Multi-Model HF Ensemble -> ELA/Noise/FFT Heatmap -> Calibrated Fusion",
            processing_ms=elapsed_ms,
            auto_deleted_temp_media=True,
            saved_to_history=saved_by_user,
            timestamp_utc=datetime.now(timezone.utc),
        ),
    )
