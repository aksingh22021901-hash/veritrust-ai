"""Audio-Video synchronization analyzer using FFmpeg WAV extraction and lip-motion cross-correlation."""

import shutil
import subprocess
import wave
from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np

from app.schemas.verification import AudioVideoSyncReport


def find_ffmpeg_binary(name: str = "ffmpeg") -> Optional[str]:
    """Locate ffmpeg or ffprobe binary on PATH or common Windows install locations."""
    found = shutil.which(name)
    if found:
        return found
    # Check WinGet Links folder on Windows if PATH hasn't refreshed in current shell
    local_app = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Links" / f"{name}.exe"
    if local_app.exists():
        return str(local_app)
    winget_pkgs = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if winget_pkgs.exists():
        matches = list(winget_pkgs.rglob(f"{name}.exe"))
        if matches:
            return str(matches[0])
    if name == "ffmpeg":
        try:
            import imageio_ffmpeg  # type: ignore

            exe = imageio_ffmpeg.get_ffmpeg_exe()
            if exe and Path(exe).exists():
                return exe
        except Exception:
            pass
    return None


def analyze_audio_video_sync(
    video_path: Path,
    job_dir: Path,
    frame_timestamps: List[float],
    lip_apertures: List[Optional[float]],
) -> AudioVideoSyncReport:
    """
    Extract audio via FFmpeg and correlate RMS speech envelope with observed lip aperture series.
    Returns honest 'not_applicable' or 'unavailable' when audio or speaking faces are absent.
    """
    ffmpeg_bin = find_ffmpeg_binary("ffmpeg")
    if not ffmpeg_bin:
        return AudioVideoSyncReport(
            has_audio=False,
            sync_status="unavailable",
            explanation="FFmpeg binary unavailable for audio stream extraction.",
        )

    audio_wav = job_dir / "extracted_audio.wav"
    cmd = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "wav",
        str(audio_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if proc.returncode != 0 or not audio_wav.exists() or audio_wav.stat().st_size < 512:
        return AudioVideoSyncReport(
            has_audio=False,
            sync_status="not_applicable",
            explanation="Video contains no usable audio stream for audio-visual lip-sync verification.",
        )

    try:
        with wave.open(str(audio_wav), "rb") as wf:
            sample_rate = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    except Exception as exc:
        return AudioVideoSyncReport(
            has_audio=True,
            sync_status="unavailable",
            explanation=f"Audio track detected, but WAV decoding failed: {exc}",
        )

    if samples.size < sample_rate * 0.4:
        return AudioVideoSyncReport(
            has_audio=True,
            sync_status="not_applicable",
            explanation="Audio track is too short (<0.4s) for cross-correlation analysis.",
        )

    overall_rms = float(np.sqrt(np.mean(samples ** 2)))
    if overall_rms < 0.005:
        return AudioVideoSyncReport(
            has_audio=True,
            sync_status="not_applicable",
            explanation="Audio track is near-silent; speech-to-lip synchronization is not applicable.",
        )

    # Filter timestamps where a face/lip aperture was measured
    valid_pairs: List[Tuple[float, float]] = [
        (ts, lip) for ts, lip in zip(frame_timestamps, lip_apertures) if lip is not None
    ]
    if len(valid_pairs) < 5:
        return AudioVideoSyncReport(
            has_audio=True,
            sync_status="not_applicable",
            explanation="Insufficient visible talking-face frames (<5) to evaluate lip-to-audio synchronization.",
        )

    # Sample RMS energy around each valid frame timestamp (+-60ms window) and across small offsets
    half_win = int(0.06 * sample_rate)
    lip_vals = np.array([p[1] for p in valid_pairs], dtype=np.float32)
    if float(np.std(lip_vals)) < 1e-4:
        return AudioVideoSyncReport(
            has_audio=True,
            sync_status="not_applicable",
            explanation="Mouth aperture remained static across sampled frames; speaker appears silent.",
        )

    lip_norm = (lip_vals - np.mean(lip_vals)) / (np.std(lip_vals) + 1e-6)

    best_corr = -1.0
    best_offset_ms = 0.0
    zero_lag_corr = 0.0

    for offset_ms in range(-400, 440, 80):
        energies = []
        for ts, _ in valid_pairs:
            center_idx = int((ts + offset_ms / 1000.0) * sample_rate)
            start = max(0, center_idx - half_win)
            end = min(samples.size, center_idx + half_win)
            if end <= start:
                energies.append(0.0)
            else:
                energies.append(float(np.sqrt(np.mean(samples[start:end] ** 2))))
        e_arr = np.array(energies, dtype=np.float32)
        if float(np.std(e_arr)) < 1e-6:
            corr = 0.0
        else:
            e_norm = (e_arr - np.mean(e_arr)) / (np.std(e_arr) + 1e-6)
            corr = float(np.mean(e_norm * lip_norm))

        if offset_ms == 0:
            zero_lag_corr = corr
        if corr > best_corr:
            best_corr = corr
            best_offset_ms = float(offset_ms)

    # Evaluate sync status conservatively
    if abs(best_offset_ms) >= 240 and best_corr - zero_lag_corr > 0.22:
        return AudioVideoSyncReport(
            has_audio=True,
            sync_status="desynchronized",
            correlation_score=round(zero_lag_corr, 3),
            estimated_offset_ms=best_offset_ms,
            explanation=(
                f"Peak audio-to-lip alignment occurred at {best_offset_ms:+.0f} ms offset "
                f"(zero-lag correlation={zero_lag_corr:.2f}, peak={best_corr:.2f}), suggesting potential lip-sync mismatch or dubbing."
            ),
        )

    if zero_lag_corr < -0.15 and best_corr < 0.12:
        return AudioVideoSyncReport(
            has_audio=True,
            sync_status="desynchronized",
            correlation_score=round(zero_lag_corr, 3),
            estimated_offset_ms=best_offset_ms,
            explanation=(
                f"Speech envelope and mouth motion exhibit weak/negative correlation ({zero_lag_corr:.2f}), "
                "which can occur in lip-sync deepfakes or off-camera narration."
            ),
        )

    return AudioVideoSyncReport(
        has_audio=True,
        sync_status="synchronized",
        correlation_score=round(max(zero_lag_corr, best_corr), 3),
        estimated_offset_ms=best_offset_ms,
        explanation=(
            f"Audio speech envelope aligns with observed lip motion (corr={max(zero_lag_corr, best_corr):.2f}, "
            f"offset={best_offset_ms:+.0f} ms)."
        ),
    )
