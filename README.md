# VeriTrust AI — Human Verification & Media Forensics Platform

**VeriTrust AI** is a scalable, privacy-first web platform for verifying whether uploaded images and videos are potentially authentic, AI-generated, or manipulated/deepfaked, paired with webcam-based human liveness challenges and a bilingual **English & हिंदी** AI Voice Assistant.

> **Scientific Integrity Notice:** No AI system can guarantee 100% media authenticity. VeriTrust AI distinguishes detected forensic evidence, ML predictions, and provenance metadata (EXIF/C2PA), and returns **Inconclusive** whenever models are unavailable or signals conflict.

---

## Key Features

- **AI Image Verification (`JPG`, `JPEG`, `PNG`, `WEBP`)**:
  - Pretrained Hugging Face Vision Transformer (`umm-maybe/AI-image-detector`) via PyTorch.
  - **AI Forensic Heatmap**: Error Level Analysis (ELA), spatial block noise-variance, and 2D FFT spectral energy rendered as an interactive overlay & split-comparison slider.
  - **Digital Authenticity Check**: EXIF camera provenance, AI software signature detection, and C2PA Content Credentials (JUMBF) marker inspection.
- **AI Video Verification (`MP4`, `MOV`, `WEBM`)**:
  - Frame extraction with **FFmpeg** + deepfake face classification (`dima806/deepfake_vs_real_image_detection`).
  - Temporal facial/color flicker & bounding-box consistency analysis.
  - **Audio-Video Synchronization**: Extracts audio via FFmpeg and cross-correlates speech RMS envelope with lip motion.
  - **Suspicious Frame Timeline**: Interactive Recharts anomaly timeline and clickable flagged frame thumbnails.
- **Human Liveness Verification**:
  - Explicit user consent required before webcam activation.
  - Randomized challenge sequence (`LOOK_STRAIGHT`, `TURN_LEFT`, `TURN_RIGHT`, `BLINK_TWICE`, `SMILE`) evaluated via **MediaPipe FaceMesh** (or OpenCV fallback), session TTL timeout, attempt logs, and honest anti-spoof caveats.
- **Bilingual Voice Assistant (English & हिंदी)**:
  - Speech-to-Text (`en-IN` / `hi-IN`), Text-to-Speech, voice navigation, file analysis triggers, report explanations in Hindi/English, and text chat alternative.
- **Detailed Reports & Downloadable PDF**:
  - Unified forensic report page with Recharts signal breakdown and ReportLab PDF export.

---

## Quick Start (Production Stack via Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

---

## Local Development Setup

### 1. Backend (FastAPI + AI Pipelines)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

> **Model Configuration:** On first run with `ENABLE_HF_MODELS=true`, `transformers` downloads the Hugging Face ViT models into `.hf_cache`. If offline or `ENABLE_HF_MODELS=false`, VeriTrust AI cleanly marks neural predictions as unavailable and avoids inventing scores.

### 2. Frontend (React + TypeScript + Vite)
```bash
cd frontend
npm install
npm run dev
```

### 3. Run Automated Tests
```bash
cd backend
pytest -v
```
