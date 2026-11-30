# VeriTrust AI — Architecture & Development Plan
**AI-Powered Real vs Fake Image, Video & Human Verification Platform**

> **Disclaimer Principle:** No AI system can guarantee 100% media authenticity. VeriTrust AI clearly separates **detected forensic evidence**, **ML model predictions**, **cryptographic/metadata provenance (EXIF/C2PA)**, and **known technical limitations**.

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript + Tailwind + Framer Motion)"]
        UI["7 Core Pages: Landing, Dashboard, Image, Video, Liveness, Voice, Report"]
        Voice["Bilingual Voice Engine (Web Speech API: Hindi + English + Chat)"]
        Cam["Webcam Consent & Live Frame Streamer"]
    end

    subgraph API["Backend API Gateway (FastAPI + Pydantic v2)"]
        Auth["Validation, Magic-Byte Guard & Security Headers"]
        Router["REST Endpoints: /api/v1/image, /video, /liveness, /voice, /reports"]
        Queue["Job Dispatcher (Celery+Redis in Prod / Async Local Fallback in Dev)"]
    end

    subgraph AI["AI & Media Forensics Engine"]
        ImgPipe["Image Pipeline: Metadata/C2PA -> HF ViT Detector -> ELA/FFT/Noise Heatmap"]
        VidPipe["Video Pipeline: FFmpeg Extract -> Frame Deepfake -> Temporal -> AV Sync"]
        LivePipe["Liveness Pipeline: Challenge Token -> MediaPipe Landmarks -> Anti-Spoof"]
    end

    subgraph Data["Storage & Lifecycle"]
        DB["PostgreSQL (Prod) / SQLite (Local Dev)"]
        Temp["Ephemeral Job Sandbox (Auto-Delete Unless Explicitly Saved)"]
        PDF["ReportLab Forensic PDF Generator"]
    end

    Client --> API
    API --> Queue
    Queue --> AI
    AI --> Data
    API --> DB
    API --> PDF
```

---

## 2. Directory Structure

```text
veritrust-ai/
├── ARCHITECTURE.md
├── README.md
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py                  # FastAPI app, lifespan, CORS, security headers, cleanup
│   │   ├── core/
│   │   │   ├── config.py            # Environment settings (DB, Redis, model IDs, limits)
│   │   │   ├── security.py          # Magic-byte validation, safe filenames, SHA-256, cleanup
│   │   │   └── database.py          # SQLAlchemy 2.0 engine (PostgreSQL or SQLite fallback)
│   │   ├── models/
│   │   │   └── verification.py      # ORM models: AnalysisRecord, LivenessSession, AttemptLog
│   │   ├── schemas/
│   │   │   └── verification.py      # Pydantic v2 request/response contracts
│   │   ├── ai/
│   │   │   ├── metadata.py          # EXIF/XMP parsing, AI generator tags, C2PA JUMBF scanner
│   │   │   ├── forensics.py         # ELA, 2D FFT spectral energy, noise variance & Heatmap PNG
│   │   │   ├── image_detector.py    # Hugging Face PyTorch detector + fusion + Inconclusive rules
│   │   │   ├── video_detector.py    # FFmpeg frame extraction, temporal & face consistency
│   │   │   ├── audio_sync.py        # FFmpeg audio envelope vs lip aperture cross-correlation
│   │   │   ├── liveness.py          # MediaPipe/OpenCV yaw, blink EAR, smile MAR, anti-spoof
│   │   │   └── voice_assistant.py   # Bilingual EN/HI intent router + report explainer + Q&A
│   │   ├── services/
│   │   │   ├── report_pdf.py        # Forensic PDF report builder (ReportLab)
│   │   │   └── storage.py           # Ephemeral temp manager + auto-purge policy
│   │   ├── workers/
│   │   │   ├── celery_app.py        # Celery + Redis configuration
│   │   │   └── tasks.py             # Async image & video verification jobs
│   │   └── api/
│   │       └── routes/
│   │           ├── health.py        # Runtime capability & model status endpoint
│   │           ├── image.py         # Image verification API
│   │           ├── video.py         # Video verification + job polling API
│   │           ├── liveness.py      # Challenge start, frame evaluation, session log API
│   │           ├── voice.py         # Voice/chat query & command interpretation API
│   │           └── reports.py       # History, JSON report, and PDF download API
│   └── tests/
│       ├── test_security_validation.py
│       ├── test_image_pipeline.py
│       ├── test_video_pipeline.py
│       ├── test_liveness.py
│       └── test_voice_and_reports.py
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── tsconfig.json
    ├── tailwind.config.ts
    ├── vite.config.ts
    └── src/
        ├── App.tsx                  # Routing, ThemeProvider (Dark/Light), VoiceContext
        ├── types/verification.ts    # Strict TypeScript interfaces matching backend schemas
        ├── services/api.ts          # Typed REST client
        ├── hooks/
        │   ├── useVoiceAssistant.ts # Web Speech API (STT/TTS EN-IN & HI-IN) + command parser
        │   └── useTheme.ts          # Persistent dark/light cybersecurity theme
        ├── components/
        │   ├── layout/Navbar.tsx    # Responsive nav + Theme toggle + Global Voice Dock
        │   ├── common/              # StatusBadge, ConfidenceGauge, ProgressPipeline, Dropzone
        │   ├── forensics/           # HeatmapOverlayViewer (Original / Heatmap / Split slider)
        │   ├── video/               # SuspiciousTimeline (interactive clickable timestamps)
        │   └── voice/               # FloatingVoiceWidget + Bilingual Quick Commands
        └── pages/
            ├── LandingPage.tsx      # Hero, How It Works, Core & Bonus Features, Start CTA
            ├── DashboardPage.tsx    # Overview, quick launch cards, recent history & stats
            ├── ImageAnalysisPage.tsx# Drag-drop, preview, C2PA/EXIF, AI Forensic Heatmap
            ├── VideoAnalysisPage.tsx# Video preview, FFmpeg timeline, flagged frames, AV sync
            ├── LivenessPage.tsx     # Consent modal, webcam, randomized challenge sequence, logs
            ├── VoiceAssistantPage.tsx# Full bilingual EN/HI voice + text forensic assistant
            └── ReportPage.tsx       # Executive verdict, charts, technical logs, PDF export
```

---

## 3. Core Engineering Safeguards

1. **No Fake Scores or Optimistic Defaults:**
   - Image verdicts: `Likely Authentic`, `Potentially AI Generated`, `Potentially Manipulated`, `Inconclusive`.
   - Never classify media as `Likely Authentic` merely because manipulation wasn't detected; positive authenticity indicators are required, and missing/low-confidence model inference returns `Inconclusive` with explicit limitations.
2. **Privacy-First Media Handling:**
   - All uploads are validated by size + magic bytes (not file extension alone).
   - Files live in an isolated temporary directory and are automatically deleted immediately after analysis unless the user explicitly checks *"Save anonymized forensic summary / preview"*.
   - Liveness verification never runs facial recognition or stores biometric identity vectors.
3. **Production & Hackathon Portability:**
   - Full Docker Compose stack (`postgres`, `redis`, `backend`, `celery-worker`, `frontend`).
   - Zero-config local mode automatically falls back to SQLite + FastAPI `BackgroundTasks` when `DATABASE_URL` / `REDIS_URL` are not running.
