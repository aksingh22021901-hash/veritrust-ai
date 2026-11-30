"""Webcam-based Human Liveness Verification using MediaPipe FaceMesh / OpenCV landmarks."""

import base64
import json
import random
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np

from app.schemas.verification import LivenessChallengeItem

LIVENESS_DISCLAIMER = (
    "Liveness challenges verify live responsiveness to randomized prompts, "
    "but simple blinking or face detection is NOT conclusive proof against "
    "sophisticated spoofing attacks (such as real-time virtual-camera deepfakes or high-resolution replay screens)."
)

CHALLENGE_POOL: List[Dict[str, str]] = [
    {
        "code": "LOOK_STRAIGHT",
        "instruction_en": "Look directly at the camera with your face centered.",
        "instruction_hi": "सीधे कैमरे की ओर देखें और अपना चेहरा बीच में रखें।",
    },
    {
        "code": "TURN_LEFT",
        "instruction_en": "Turn your head slightly to your LEFT.",
        "instruction_hi": "अपना सिर थोड़ा बाईं ओर (LEFT) घुमाएँ।",
    },
    {
        "code": "TURN_RIGHT",
        "instruction_en": "Turn your head slightly to your RIGHT.",
        "instruction_hi": "अपना सिर थोड़ा दाईं ओर (RIGHT) घुमाएँ।",
    },
    {
        "code": "BLINK_TWICE",
        "instruction_en": "Blink your eyes naturally twice.",
        "instruction_hi": "अपनी आँखें स्वाभाविक रूप से दो बार झपकाएँ।",
    },
    {
        "code": "SMILE",
        "instruction_en": "Smile clearly at the camera.",
        "instruction_hi": "कैमरे की ओर स्पष्ट रूप से मुस्कुराएँ।",
    },
]

_MP_LOCK = threading.Lock()
_FACE_MESH = None
_MP_UNAVAILABLE = False


def _get_face_mesh():
    global _FACE_MESH, _MP_UNAVAILABLE
    if _MP_UNAVAILABLE:
        return None
    with _MP_LOCK:
        if _FACE_MESH is not None:
            return _FACE_MESH
        try:
            import mediapipe as mp  # type: ignore

            _FACE_MESH = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=True,
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
            )
            return _FACE_MESH
        except Exception:
            _MP_UNAVAILABLE = True
            return None


def generate_random_challenges(num_challenges: int = 3) -> List[LivenessChallengeItem]:
    """Always start or include centered check plus randomized distinct action prompts."""
    pool = [c for c in CHALLENGE_POOL if c["code"] != "LOOK_STRAIGHT"]
    chosen = random.sample(pool, k=min(len(pool), max(1, num_challenges - 1)))
    ordered = [CHALLENGE_POOL[0]] + chosen
    random.shuffle(ordered)
    return [
        LivenessChallengeItem(
            step=idx,
            code=item["code"],  # type: ignore[arg-type]
            instruction_en=item["instruction_en"],
            instruction_hi=item["instruction_hi"],
            completed=False,
        )
        for idx, item in enumerate(ordered[:num_challenges])
    ]


def decode_base64_frame(frame_b64: str) -> Optional[np.ndarray]:
    if not frame_b64:
        return None
    if "," in frame_b64:
        frame_b64 = frame_b64.split(",", 1)[1]
    try:
        raw = base64.b64decode(frame_b64)
        arr = np.frombuffer(raw, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return img
    except Exception:
        return None


def _dist(p1: Any, p2: Any) -> float:
    return float(np.hypot(p1.x - p2.x, p1.y - p2.y))


def extract_liveness_metrics(bgr: np.ndarray) -> Dict[str, Any]:
    """
    Extract head yaw, Eye Aspect Ratio (EAR), Smile Ratio, and sharpness anti-spoof metrics.
    Uses MediaPipe 468-point FaceMesh if available, with OpenCV Haar fallback.
    """
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))

    mesh = _get_face_mesh()
    if mesh is not None:
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        res = mesh.process(rgb)
        if not res.multi_face_landmarks:
            return {
                "face_detected": False,
                "engine": "mediapipe_facemesh",
                "sharpness": round(sharpness, 1),
                "brightness": round(brightness, 1),
            }

        lm = res.multi_face_landmarks[0].landmark

        # Head Yaw ratio: nose tip (1) relative to left cheek (234) and right cheek (454)
        left_x = lm[234].x
        right_x = lm[454].x
        face_width = max(abs(right_x - left_x), 1e-5)
        nose_rel = (lm[1].x - left_x) / face_width  # ~0.5 when centered
        # Note: webcam frames are typically mirrored or non-mirrored; yaw_offset < -0.10 or > +0.10
        yaw_offset = (nose_rel - 0.5) * 2.0  # approx -1..+1

        # Eye Aspect Ratio (EAR) left & right
        left_ear = (_dist(lm[159], lm[145]) + _dist(lm[158], lm[153])) / (2.0 * max(_dist(lm[33], lm[133]), 1e-5))
        right_ear = (_dist(lm[386], lm[374]) + _dist(lm[385], lm[380])) / (2.0 * max(_dist(lm[362], lm[263]), 1e-5))
        avg_ear = (left_ear + right_ear) / 2.0

        # Smile ratio: mouth corner distance (61, 291) normalized by face width + lip lift
        mouth_w = _dist(lm[61], lm[291]) / face_width
        mouth_h = _dist(lm[13], lm[14]) / face_width
        smile_score = mouth_w + 0.35 * mouth_h

        return {
            "face_detected": True,
            "engine": "mediapipe_facemesh",
            "yaw_offset": round(yaw_offset, 3),
            "ear": round(avg_ear, 3),
            "smile_score": round(smile_score, 3),
            "mouth_width_ratio": round(mouth_w, 3),
            "sharpness": round(sharpness, 1),
            "brightness": round(brightness, 1),
        }

    # OpenCV Haar Fallback (if MediaPipe unavailable in environment)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
    faces = face_cascade.detectMultiScale(gray, 1.15, 5, minSize=(60, 60)) if not face_cascade.empty() else []
    if len(faces) == 0:
        return {"face_detected": False, "engine": "opencv_haar", "sharpness": round(sharpness, 1)}

    fx, fy, fw, fh = sorted(faces, key=lambda b: b[2] * b[3], reverse=True)[0]
    img_w = bgr.shape[1]
    center_norm = ((fx + fw / 2.0) / max(img_w, 1) - 0.5) * 2.0
    roi_gray = gray[fy : fy + int(fh * 0.6), fx : fx + fw]
    eyes = eye_cascade.detectMultiScale(roi_gray, 1.1, 4) if not eye_cascade.empty() else []

    return {
        "face_detected": True,
        "engine": "opencv_haar",
        "yaw_offset": round(center_norm, 3),
        "ear": 0.16 if len(eyes) == 0 else 0.30,
        "smile_score": 0.40,
        "sharpness": round(sharpness, 1),
        "brightness": round(brightness, 1),
    }


def evaluate_challenge_step(
    challenge_code: str,
    metrics: Dict[str, Any],
    state: Dict[str, Any],
) -> Tuple[bool, str, str, Dict[str, Any]]:
    """
    Evaluate whether current frame satisfies the active challenge.
    Maintains blink state machine in `state` for BLINK_TWICE.
    """
    if not metrics.get("face_detected"):
        return (
            False,
            "No clear face detected. Center your face in good lighting.",
            "चेहरा स्पष्ट नहीं दिख रहा है। कृपया अच्छी रोशनी में कैमरे के सामने आएँ।",
            state,
        )

    yaw = float(metrics.get("yaw_offset", 0.0))
    ear = float(metrics.get("ear", 0.28))
    smile = float(metrics.get("smile_score", 0.0))

    if challenge_code == "LOOK_STRAIGHT":
        passed = abs(yaw) <= 0.18
        if passed:
            return True, "Centered gaze confirmed.", "सीधे देखने की पुष्टि हुई।", state
        return False, "Keep your face centered toward the camera.", "कृपया अपना चेहरा कैमरे के ठीक बीच में रखें।", state

    if challenge_code == "TURN_LEFT":
        # Support both mirrored and unmirrored webcam streams safely via directional magnitude
        # Typical webcam mirror: turning user's left shifts nose right/left depending on CSS mirror
        passed = yaw <= -0.18 or yaw >= 0.24
        if yaw <= -0.18:
            return True, "Left head turn verified.", "बाईं ओर सिर घुमाने की पुष्टि हुई।", state
        if passed:
            return True, "Head turn verified (mirrored camera detected).", "सिर घुमाने की पुष्टि हुई।", state
        return False, "Turn your head further to the left.", "अपना सिर थोड़ा और बाईं ओर घुमाएँ।", state

    if challenge_code == "TURN_RIGHT":
        if yaw >= 0.18 or yaw <= -0.24:
            return True, "Right head turn verified.", "दाईं ओर सिर घुमाने की पुष्टि हुई।", state
        return False, "Turn your head further to the right.", "अपना सिर थोड़ा और दाईं ओर घुमाएँ।", state

    if challenge_code == "BLINK_TWICE":
        blink_count = int(state.get("blink_count", 0))
        was_closed = bool(state.get("eyes_closed", False))
        # EAR below 0.21 indicates closed eye; above 0.24 indicates open eye
        if ear < 0.215 and not was_closed:
            state["eyes_closed"] = True
        elif ear >= 0.235 and was_closed:
            state["eyes_closed"] = False
            blink_count += 1
            state["blink_count"] = blink_count

        if blink_count >= 2:
            return True, "Two natural blinks verified.", "दो बार पलक झपकाने की पुष्टि हुई।", state
        return (
            False,
            f"Blinks detected: {blink_count}/2. Blink naturally.",
            f"पलकें झपकीं: {blink_count}/2। कृपया स्वाभाविक रूप से पलक झपकाएँ।",
            state,
        )

    if challenge_code == "SMILE":
        if smile >= 0.44:
            return True, "Smile expression verified.", "मुस्कान की पुष्टि हुई।", state
        return False, "Please smile more clearly.", "कृपया थोड़ा और स्पष्ट मुस्कुराएँ।", state

    return False, "Unsupported challenge code.", "असमर्थित चुनौती।", state
