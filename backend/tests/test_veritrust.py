"""End-to-end API and pipeline tests for VeriTrust AI."""

import base64
import io
from pathlib import Path
import cv2
import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import get_settings
from app.main import app


def _make_png_bytes(width: int = 160, height: int = 160, with_c2pa: bool = False) -> bytes:
    arr = np.random.randint(40, 210, (height, width, 3), dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()
    if with_c2pa:
        data += b"\x00\x00\x00\x10jumbc2pa.assertions"
    return data


def _make_ai_tagged_png_bytes() -> bytes:
    from PIL.PngImagePlugin import PngInfo

    arr = np.full((128, 128, 3), 120, dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    meta = PngInfo()
    meta.add_text("parameters", "Steps: 30, Sampler: Euler a, CFG scale: 7, Model: SDXL")
    buf = io.BytesIO()
    img.save(buf, format="PNG", pnginfo=meta)
    return buf.getvalue()


def _make_sample_mp4_bytes(tmp_path: Path) -> bytes:
    vid_file = tmp_path / "sample.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(vid_file), fourcc, 10.0, (160, 120))
    for i in range(15):
        frame = np.full((120, 160, 3), (i * 15) % 255, dtype=np.uint8)
        cv2.circle(frame, (80, 60), 25, (200, 180, 160), -1)
        writer.write(frame)
    writer.release()
    return vid_file.read_bytes()


def test_health_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"


def test_reject_malicious_mz_disguised_as_jpg():
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/image/analyze",
            files={"file": ("evil.jpg", b"MZ\x90\x00\x03\x00\x00\x00executable_payload", "image/jpeg")},
        )
        assert res.status_code == 400
        assert "security inspection" in res.json()["detail"].lower()


def test_reject_unsupported_extension():
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/image/analyze",
            files={"file": ("script.exe", b"MZ1234567890", "application/octet-stream")},
        )
        assert res.status_code == 400


def test_image_pipeline_ai_metadata_and_heatmap():
    settings = get_settings()
    settings.ENABLE_HF_MODELS = False  # deterministic test without huge model download
    png_bytes = _make_ai_tagged_png_bytes()

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/image/analyze",
            files={"file": ("sdxl_gen.png", png_bytes, "image/png")},
            data={"save_result": "true"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["prediction"] == "Potentially AI Generated"
        assert data["provenance"]["ai_software_signature"] is not None
        assert data["forensic_heatmap"]["available"] is True
        assert len(data["forensic_heatmap"]["overlay_base64"]) > 100
        assert data["processing_info"]["auto_deleted_temp_media"] is True


def test_image_pipeline_c2pa_and_offline_inconclusive():
    settings = get_settings()
    settings.ENABLE_HF_MODELS = False
    png_c2pa = _make_png_bytes(with_c2pa=True)

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/image/analyze",
            files={"file": ("signed.png", png_c2pa, "image/png")},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["provenance"]["c2pa_detected"] is True
        assert data["prediction"] == "Inconclusive"
        assert data["model_prediction"]["mode"] == "inconclusive_unavailable"

        # Check PDF export works for this report
        pdf_res = client.get(f"/api/v1/reports/{data['id']}/pdf")
        assert pdf_res.status_code == 200
        assert pdf_res.content.startswith(b"%PDF-")


def test_video_pipeline_sync_mode(tmp_path: Path):
    settings = get_settings()
    settings.ENABLE_HF_MODELS = False
    mp4_bytes = _make_sample_mp4_bytes(tmp_path)

    with TestClient(app) as client:
        res = client.post(
            "/api/v1/video/analyze",
            files={"file": ("clip.mp4", mp4_bytes, "video/mp4")},
            data={"sync_mode": "true", "save_result": "true"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "completed"
        assert data["frames_analyzed"] >= 1
        assert data["audio_video_sync"]["has_audio"] is False


def test_liveness_consent_and_frame_evaluation():
    with TestClient(app) as client:
        denied = client.post("/api/v1/liveness/start", json={"consent_granted": False})
        assert denied.status_code == 400

        started = client.post("/api/v1/liveness/start", json={"consent_granted": True, "num_challenges": 3})
        assert started.status_code == 200
        sess = started.json()
        assert len(sess["challenges"]) == 3

        # Send a valid blank JPEG frame to verify graceful "no face detected" handling
        blank = np.zeros((240, 320, 3), dtype=np.uint8)
        _, buf = cv2.imencode(".jpg", blank)
        b64 = base64.b64encode(buf.tobytes()).decode("ascii")

        ev = client.post(
            "/api/v1/liveness/evaluate",
            json={"session_id": sess["session_id"], "frame_base64": b64},
        )
        assert ev.status_code == 200
        ev_body = ev.json()
        assert ev_body["status"] == "active"
        assert ev_body["step_passed"] is False
        assert len(ev_body["attempt_logs"]) == 1


def test_voice_assistant_bilingual_hindi_and_english():
    with TestClient(app) as client:
        res_en = client.post(
            "/api/v1/voice/query",
            json={"text": "Start human verification", "language": "auto"},
        )
        assert res_en.status_code == 200
        assert res_en.json()["action"] == "start_liveness"
        assert res_en.json()["target_route"] == "/liveness"

        res_hi = client.post(
            "/api/v1/voice/query",
            json={"text": "Explain my verification report in Hindi", "language": "auto"},
        )
        assert res_hi.status_code == 200
        assert res_hi.json()["language"] == "hi"
        assert res_hi.json()["speech_lang_code"] == "hi-IN"


def test_label_parsing_word_boundaries_and_calibration():
    from app.ai.image_detector import _calibrate_verdict, _parse_ai_probability

    p1, _ = _parse_ai_probability([{"label": "hum", "score": 0.96}, {"label": "ai", "score": 0.04}])
    assert p1 == 0.04

    p2, _ = _parse_ai_probability([{"label": "artificial", "score": 0.87}, {"label": "human", "score": 0.13}])
    assert p2 == 0.87

    # Ensure substring 'ai' inside 'portrait' does NOT falsely trigger AI label
    p3, _ = _parse_ai_probability([{"label": "portrait", "score": 0.90}, {"label": "real", "score": 0.95}])
    assert p3 == 0.05

    settings = get_settings()

    # WhatsApp-like real image (EXIF stripped, strong neural real score) -> Likely Authentic
    verdict_wa, conf_wa, _ = _calibrate_verdict(
        ai_prob=0.04,
        per_model_probs={settings.HF_IMAGE_DETECTOR_MODEL: 0.03, settings.HF_IMAGE_SECONDARY_MODEL: 0.06},
        model_available=True,
        ela_score=0.11,
        noise_score=0.38,
        fft_score=0.10,
        face_mismatch=0.0,
        has_exif=False,
        has_camera_info=False,
        c2pa_detected=False,
        ai_signature=None,
        editing_software=None,
    )
    assert verdict_wa == "Likely Authentic"
    assert conf_wa >= 68.0

    # AI image with 66% ensemble score -> Potentially AI Generated
    verdict_ai, conf_ai, _ = _calibrate_verdict(
        ai_prob=0.66,
        per_model_probs={settings.HF_IMAGE_DETECTOR_MODEL: 0.74, settings.HF_IMAGE_SECONDARY_MODEL: 0.52},
        model_available=True,
        ela_score=0.11,
        noise_score=0.69,
        fft_score=0.15,
        face_mismatch=0.33,
        has_exif=True,
        has_camera_info=False,
        c2pa_detected=False,
        ai_signature=None,
        editing_software=None,
    )
    assert verdict_ai == "Potentially AI Generated"
    assert conf_ai >= 66.0

    # Severe inter-model conflict -> Inconclusive
    verdict_conflict, _, _ = _calibrate_verdict(
        ai_prob=0.45,
        per_model_probs={settings.HF_IMAGE_DETECTOR_MODEL: 0.12, settings.HF_IMAGE_SECONDARY_MODEL: 0.88},
        model_available=True,
        ela_score=0.15,
        noise_score=0.30,
        fft_score=0.10,
        face_mismatch=0.0,
        has_exif=False,
        has_camera_info=False,
        c2pa_detected=False,
        ai_signature=None,
        editing_software=None,
    )
    assert verdict_conflict == "Inconclusive"
