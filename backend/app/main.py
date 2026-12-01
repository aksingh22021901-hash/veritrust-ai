"""FastAPI application entrypoint for VeriTrust AI."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health, image, liveness, reports, video, voice
from app.core.config import get_settings
from app.core.database import init_db
from app.core.security import sweep_expired_temp_dirs


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    sweep_expired_temp_dirs()
    yield
    sweep_expired_temp_dirs()


settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-Powered Real vs Fake Image, Video & Human Liveness Verification Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://veritrust-ai-bbto.netlify.app", "http://localhost:5173", "http://127.0.0.1:5173"], allow_origin_regex="https://.*\.netlify\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


prefix = settings.API_V1_PREFIX
app.include_router(health.router, prefix=prefix)
app.include_router(image.router, prefix=prefix)
app.include_router(video.router, prefix=prefix)
app.include_router(liveness.router, prefix=prefix)
app.include_router(voice.router, prefix=prefix)
app.include_router(reports.router, prefix=prefix)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": f"{prefix}/health",
    }
