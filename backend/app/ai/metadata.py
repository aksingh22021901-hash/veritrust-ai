"""Image metadata, EXIF/XMP parsing, and C2PA Digital Authenticity provenance scanner."""

import io
import re
from typing import Any, Dict, Tuple
from PIL import Image, ExifTags

from app.schemas.verification import ProvenanceReport

AI_SOFTWARE_PATTERNS = [
    ("Midjourney", re.compile(r"midjourney", re.I)),
    ("Stable Diffusion / Automatic1111", re.compile(r"(stable\s*diffusion|automatic1111|sdxl|webui|cfg scale|sampler:)", re.I)),
    ("ComfyUI", re.compile(r"comfyui", re.I)),
    ("DALL-E / OpenAI", re.compile(r"(dall-?e|openai|c2pa\.ai_generated)", re.I)),
    ("Adobe Firefly", re.compile(r"firefly", re.I)),
    ("Flux / Black Forest Labs", re.compile(r"(black\s*forest\s*labs|flux\.1)", re.I)),
    ("Google Imagen / SynthID", re.compile(r"(imagen|synthid)", re.I)),
    ("InvokeAI / Leonardo", re.compile(r"(invokeai|leonardo\.ai|dreamstudio)", re.I)),
]

EDITING_SOFTWARE_PATTERNS = [
    ("Adobe Photoshop", re.compile(r"photoshop", re.I)),
    ("Adobe Lightroom", re.compile(r"lightroom", re.I)),
    ("GIMP", re.compile(r"\bgimp\b", re.I)),
    ("Canva", re.compile(r"\bcanva\b", re.I)),
    ("PicsArt / FaceApp / Remini", re.compile(r"(picsart|faceapp|remini|snapseed)", re.I)),
]

C2PA_MARKERS = (
    b"c2pa",
    b"jumb",
    b"ca.contentauthenticity",
    b"c2pa.assertions",
    b"c2pa.claim",
)


def scan_c2pa_markers(raw_bytes: bytes) -> Tuple[bool, str]:
    """Scan binary container/JUMBF segments for C2PA Content Credentials markers."""
    lower_window = raw_bytes[: min(len(raw_bytes), 2 * 1024 * 1024)]
    hits = [m.decode("ascii", errors="ignore") for m in C2PA_MARKERS if m in lower_window]
    if b"c2pa" in lower_window and (b"jumb" in lower_window or b"c2pa.claim" in lower_window or b"c2pa.assertions" in lower_window):
        return (
            True,
            f"C2PA JUMBF markers present ({', '.join(hits[:4])}); cryptographic root certificate chain requires external C2PA trust-list verification.",
        )
    if hits:
        return (
            True,
            f"Partial Content Credentials marker detected ({', '.join(hits[:3])}); full C2PA signature not locally verified.",
        )
    return False, "No C2PA Content Credentials (JUMBF) found in file."


def analyze_image_metadata(raw_bytes: bytes) -> Tuple[ProvenanceReport, str | None]:
    """
    Extract EXIF, PNG info chunks, XMP strings, AI generator traces, and C2PA markers.
    Returns (ProvenanceReport, detected_editing_software_name_or_None).
    """
    c2pa_detected, c2pa_status = scan_c2pa_markers(raw_bytes)

    metadata_tags: Dict[str, Any] = {}
    has_exif = False
    camera_make: str | None = None
    camera_model: str | None = None
    software: str | None = None

    with Image.open(io.BytesIO(raw_bytes)) as img:
        # 1. Standard PNG / WebP / JPEG info dictionary
        for key, val in (img.info or {}).items():
            if key in ("icc_profile", "exif"):
                continue
            text_val = str(val)
            if len(text_val) > 500:
                text_val = text_val[:500] + "..."
            metadata_tags[str(key)] = text_val

        # 2. EXIF tags
        try:
            exif = img.getexif()
            if exif and len(exif) > 0:
                has_exif = True
                for tag_id, value in exif.items():
                    tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    str_val = str(value).strip()
                    if len(str_val) > 250:
                        str_val = str_val[:250] + "..."
                    metadata_tags[f"EXIF:{tag_name}"] = str_val
                    if tag_name == "Make":
                        camera_make = str_val
                    elif tag_name == "Model":
                        camera_model = str_val
                    elif tag_name == "Software":
                        software = str_val
        except Exception:
            pass

    # 3. Also scan XMP/text snippet from raw bytes for software/generator tags
    xmp_match = re.search(rb"<x:xmpmeta[\s\S]{0,16000}?</x:xmpmeta>", raw_bytes)
    xmp_text = xmp_match.group(0).decode("utf-8", errors="ignore") if xmp_match else ""
    combined_text = " ".join([str(v) for v in metadata_tags.values()]) + " " + xmp_text

    ai_signature: str | None = None
    for label, pattern in AI_SOFTWARE_PATTERNS:
        if pattern.search(combined_text):
            ai_signature = label
            break

    editing_software: str | None = None
    for label, pattern in EDITING_SOFTWARE_PATTERNS:
        if pattern.search(combined_text):
            editing_software = label
            break

    if not software and editing_software:
        software = editing_software

    # Keep only safe summary keys in response (max 25 entries)
    trimmed_tags = dict(list(metadata_tags.items())[:25])

    report = ProvenanceReport(
        has_exif=has_exif,
        camera_make=camera_make,
        camera_model=camera_model,
        software=software,
        ai_software_signature=ai_signature,
        c2pa_detected=c2pa_detected,
        c2pa_status=c2pa_status,
        metadata_tags=trimmed_tags,
    )
    return report, editing_software
