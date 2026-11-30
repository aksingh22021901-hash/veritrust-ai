"""Visual artifact analysis & AI Forensic Heatmap generator (ELA, Noise Variance, 2D FFT)."""

import base64
import io
from typing import Any, Dict, List, Tuple
import cv2
import numpy as np
from PIL import Image

from app.schemas.verification import ForensicHeatmapData


def _to_base64_png(bgr_image: np.ndarray) -> str:
    success, buf = cv2.imencode(".png", bgr_image)
    if not success:
        return ""
    return base64.b64encode(buf.tobytes()).decode("ascii")


def compute_ela_map(pil_rgb: Image.Image, quality: int = 90) -> Tuple[np.ndarray, float]:
    """
    Error Level Analysis: recompress image as JPEG and measure per-pixel compression residual.
    Localized splicing or pasted regions exhibit noticeably higher or lower error levels.
    """
    buf = io.BytesIO()
    pil_rgb.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    recompressed = Image.open(buf).convert("RGB")

    orig_arr = np.asarray(pil_rgb, dtype=np.float32)
    recomp_arr = np.asarray(recompressed, dtype=np.float32)
    diff = np.abs(orig_arr - recomp_arr)
    gray_diff = np.mean(diff, axis=2)

    # Normalize against robust 98th percentile while tracking global energy
    mean_residual = float(np.mean(gray_diff))
    p95 = float(np.percentile(gray_diff, 95))
    # Ratio of peak localized residual to overall image residual highlights tampering hotspots
    spread_score = min(1.0, max(0.0, (p95 - mean_residual) / 28.0))

    norm_map = gray_diff / max(p95, 12.0)
    norm_map = np.clip(norm_map, 0.0, 1.0)
    return norm_map.astype(np.float32), round(spread_score, 4)


def compute_noise_inconsistency_map(gray: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    Compute spatial high-pass noise residual across blocks.
    Authentic camera images tend to have uniform sensor noise; splices/inpainting alter local variance.
    """
    blurred = cv2.GaussianBlur(gray.astype(np.float32), (5, 5), 1.0)
    residual = np.abs(gray.astype(np.float32) - blurred)

    h, w = residual.shape
    grid_rows, grid_cols = 8, 8
    bh = max(8, h // grid_rows)
    bw = max(8, w // grid_cols)

    block_stds = np.zeros((grid_rows, grid_cols), dtype=np.float32)
    for r in range(grid_rows):
        for c in range(grid_cols):
            y0, y1 = r * bh, min(h, (r + 1) * bh)
            x0, x1 = c * bw, min(w, (c + 1) * bw)
            patch = residual[y0:y1, x0:x1]
            if patch.size > 0:
                block_stds[r, c] = float(np.std(patch))

    median_std = float(np.median(block_stds)) + 1e-5
    deviation = np.abs(block_stds - median_std) / median_std
    inconsistency_score = float(min(1.0, np.percentile(deviation, 90) / 1.4))

    upsampled = cv2.resize(deviation, (w, h), interpolation=cv2.INTER_CUBIC)
    upsampled = np.clip(upsampled / max(float(np.max(upsampled)), 1.0), 0.0, 1.0)
    return upsampled.astype(np.float32), round(inconsistency_score, 4)


def compute_fft_anomaly_score(gray: np.ndarray) -> float:
    """
    Analyze 2D FFT high-frequency spectrum for periodic GAN/upsampling peaks or unnatural smoothing.
    """
    resized = cv2.resize(gray.astype(np.float32), (256, 256), interpolation=cv2.INTER_AREA)
    f = np.fft.fft2(resized)
    fshift = np.fft.fftshift(f)
    magnitude = np.log1p(np.abs(fshift))

    cy, cx = 128, 128
    y_idx, x_idx = np.ogrid[:256, :256]
    radius = np.sqrt((y_idx - cy) ** 2 + (x_idx - cx) ** 2)

    mid_band = magnitude[(radius >= 24) & (radius < 68)]
    high_band = magnitude[(radius >= 68) & (radius <= 122)]
    if high_band.size == 0 or mid_band.size == 0:
        return 0.0

    # High-frequency localized grid spikes (p99.5 vs median) and mid-to-high energy rolloff
    high_p99 = float(np.percentile(high_band, 99.5))
    high_med = float(np.median(high_band)) + 1e-5
    peak_ratio = (high_p99 - high_med) / high_med

    mid_mean = float(np.mean(mid_band)) + 1e-5
    high_mean = float(np.mean(high_band))
    drop_ratio = (mid_mean - high_mean) / mid_mean

    peak_anomaly = max(0.0, min(1.0, (peak_ratio - 0.16) / 0.35))
    smooth_anomaly = max(0.0, min(1.0, (drop_ratio - 0.12) / 0.28))
    return round(float(0.5 * peak_anomaly + 0.5 * smooth_anomaly), 4)


def detect_face_background_mismatch(bgr: np.ndarray, noise_map: np.ndarray) -> Tuple[int, float]:
    """Detect faces with OpenCV Haar cascade and compare internal noise/texture vs background."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    face_cascade = cv2.CascadeClassifier(cascade_path)
    if face_cascade.empty():
        return 0, 0.0

    faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(48, 48))
    if len(faces) == 0:
        return 0, 0.0

    h, w = gray.shape
    mask = np.zeros((h, w), dtype=bool)
    for (fx, fy, fw, fh) in faces:
        mask[fy : min(h, fy + fh), fx : min(w, fx + fw)] = True

    face_vals = noise_map[mask]
    bg_vals = noise_map[~mask]
    if face_vals.size == 0 or bg_vals.size == 0:
        return len(faces), 0.0

    mismatch = abs(float(np.mean(face_vals)) - float(np.mean(bg_vals)))
    return int(len(faces)), round(min(1.0, mismatch * 2.5), 4)


def generate_forensic_heatmap(raw_bytes: bytes) -> Tuple[ForensicHeatmapData, Dict[str, Any]]:
    """
    Run full visual forensic pipeline and produce a PNG heatmap + overlay highlighting suspicious regions.
    """
    with Image.open(io.BytesIO(raw_bytes)) as pil_img:
        pil_rgb = pil_img.convert("RGB")
        orig_w, orig_h = pil_rgb.size

        # Downscale only for visualization/analysis while preserving aspect ratio (max 768px)
        max_dim = 768
        scale = min(1.0, max_dim / max(orig_w, orig_h))
        proc_w = max(64, int(orig_w * scale))
        proc_h = max(64, int(orig_h * scale))
        proc_pil = pil_rgb.resize((proc_w, proc_h), Image.Resampling.LANCZOS)

    rgb_np = np.asarray(proc_pil)
    bgr_np = cv2.cvtColor(rgb_np, cv2.COLOR_RGB2BGR)
    gray_np = cv2.cvtColor(bgr_np, cv2.COLOR_BGR2GRAY)

    ela_map, ela_score = compute_ela_map(proc_pil)
    noise_map, noise_score = compute_noise_inconsistency_map(gray_np)
    fft_score = compute_fft_anomaly_score(gray_np)
    face_count, face_mismatch = detect_face_background_mismatch(bgr_np, noise_map)

    # Combine spatial maps and smooth for clean visual forensic heatmap
    combined = 0.55 * ela_map + 0.45 * noise_map
    combined = cv2.GaussianBlur(combined, (21, 21), 0)
    c_max = float(np.max(combined))
    if c_max > 1e-5:
        combined_norm = np.clip(combined / c_max, 0.0, 1.0)
    else:
        combined_norm = combined

    heatmap_u8 = (combined_norm * 255).astype(np.uint8)
    heatmap_color = cv2.applyColorMap(heatmap_u8, cv2.COLORMAP_JET)
    overlay = cv2.addWeighted(bgr_np, 0.58, heatmap_color, 0.42, 0)

    # Extract top localized hotspot bounding boxes (> 0.72 intensity)
    thresh = (combined_norm > 0.72).astype(np.uint8) * 255
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions: List[Dict[str, Any]] = []
    min_area = (proc_w * proc_h) * 0.008
    for cnt in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
        area = cv2.contourArea(cnt)
        if area < min_area:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        intensity = float(np.mean(combined_norm[y : y + bh, x : x + bw]))
        regions.append(
            {
                "x_pct": round(x / proc_w * 100, 1),
                "y_pct": round(y / proc_h * 100, 1),
                "w_pct": round(bw / proc_w * 100, 1),
                "h_pct": round(bh / proc_h * 100, 1),
                "intensity": round(intensity, 3),
                "note": "Elevated ELA / noise variance residual",
            }
        )

    explanation = (
        f"Forensic map combines Error Level Analysis (score={ela_score:.2f}), "
        f"spatial noise variance (score={noise_score:.2f}), and 2D FFT spectral energy (score={fft_score:.2f}). "
        "Warm (red/yellow) zones indicate regions with compression or noise residuals differing from the rest of the frame; "
        "cool (blue) zones appear consistent."
    )

    heatmap_data = ForensicHeatmapData(
        available=True,
        heatmap_base64=_to_base64_png(heatmap_color),
        overlay_base64=_to_base64_png(overlay),
        ela_mean_score=ela_score,
        noise_inconsistency_score=noise_score,
        high_freq_anomaly_score=fft_score,
        suspicious_regions=regions,
        explanation=explanation,
    )
    extra = {
        "width": orig_w,
        "height": orig_h,
        "face_count": face_count,
        "face_bg_mismatch": face_mismatch,
    }
    return heatmap_data, extra
