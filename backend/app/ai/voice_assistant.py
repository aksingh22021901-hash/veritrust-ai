"""Bilingual (Hindi + English) AI Voice Assistant for navigation, commands, and forensic Q&A."""

import json
import re
from typing import Literal, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.verification import VerificationRecord
from app.schemas.verification import VoiceQueryResponse

HINDI_KEYWORDS = {
    "hindi", "mein", "batao", "samjhao", "kya", "kaise", "kyu", "kyon",
    "tasveer", "photo", "nakli", "asli", "jaanch", "shuru", "karo", "dikhao",
    "रिपोर्ट", "हिंदी", "समझाओ", "असली", "नकली", "फोटो", "वीडियो", "जांच",
}


def detect_language(text: str, requested: Literal["auto", "en", "hi"]) -> Literal["en", "hi"]:
    if requested in ("en", "hi"):
        return requested
    # Devanagari Unicode block
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
    if "in hindi" in text.lower() or "hindi mein" in text.lower() or len(tokens & HINDI_KEYWORDS) >= 2:
        return "hi"
    return "en"


def _format_report_explanation(rec: VerificationRecord, lang: Literal["en", "hi"]) -> str:
    try:
        data = json.loads(rec.report_json)
    except Exception:
        data = {}

    pred = rec.prediction
    conf = rec.confidence_score
    fname = rec.filename or rec.media_type
    reason = data.get("explanation", "")
    provenance = data.get("provenance", {})
    c2pa = provenance.get("c2pa_status", "Not checked")
    indicators = data.get("indicators", [])
    top_ind = "; ".join(f"{i.get('name')}: {i.get('summary')}" for i in indicators[:3])

    if lang == "hi":
        verdict_hi = {
            "Likely Authentic": "संभवतः वास्तविक (Likely Authentic)",
            "Potentially AI Generated": "संभावित रूप से AI जनित (Potentially AI Generated)",
            "Potentially Manipulated": "संभावित रूप से छेड़छाड़ किया गया (Potentially Manipulated)",
            "Potentially Deepfake / Manipulated": "संभावित डीपफेक / छेड़छाड़ (Potentially Deepfake)",
            "Inconclusive": "अनिर्णायक (Inconclusive)",
            "Passed": "सफल (Passed)",
        }.get(pred, pred)

        return (
            f"फ़ाइल '{fname}' की जांच रिपोर्ट: परिणाम {verdict_hi} है और कॉन्फिडेंस स्कोर {conf:.1f}% है। "
            f"मुख्य कारण: {reason} "
            f"प्रमुख संकेत: {top_ind or 'उपलब्ध नहीं'}। "
            f"डिजिटल प्रमाणिकता (C2PA): {c2pa}। "
            "ध्यान दें: कोई भी AI सिस्टम 100% प्रमाणिकता की गारंटी नहीं दे सकता।"
        )

    return (
        f"Verification summary for '{fname}': The result is {pred} with a {conf:.1f}% confidence score. "
        f"Reason: {reason} "
        f"Key indicators: {top_ind or 'N/A'}. "
        f"Provenance check: {c2pa}. "
        "Note: No AI detector can guarantee 100% authenticity."
    )


def process_voice_query(
    text: str,
    language: Literal["auto", "en", "hi"],
    db: Session,
    latest_report_id: Optional[str] = None,
) -> VoiceQueryResponse:
    """Interpret user voice/text query and return bilingual response + UI command action."""
    lang = detect_language(text, language)
    q = text.lower().strip()
    speech_code: Literal["en-IN", "hi-IN"] = "hi-IN" if lang == "hi" else "en-IN"

    # Fetch latest report if ID provided, else most recent completed record
    report: Optional[VerificationRecord] = None
    if latest_report_id:
        report = db.query(VerificationRecord).filter(VerificationRecord.id == latest_report_id).first()
    if report is None:
        report = (
            db.query(VerificationRecord)
            .filter(VerificationRecord.status == "completed")
            .order_by(VerificationRecord.created_at.desc())
            .first()
        )

    # 1. Human liveness start command
    if any(k in q for k in ("liveness", "human verification", "webcam", "live check", "इंसान", "लाइव", "ह्यूमन वेरिफिकेशन")):
        reply = (
            "लाइव ह्यूमन वेरिफिकेशन पेज खोल रही हूँ। कृपया पहले वेबकैम की अनुमति दें और रैंडम निर्देशों का पालन करें।"
            if lang == "hi"
            else "Opening Human Liveness Verification. Please review the consent prompt before activating your webcam."
        )
        return VoiceQueryResponse(
            language=lang,
            intent="start_liveness",
            action="start_liveness",
            target_route="/liveness",
            reply_text=reply,
            speech_lang_code=speech_code,
            suggested_prompts=["Explain my report in Hindi", "How does liveness detection work?"],
        )

    # 2. Explain report / why suspicious
    if any(k in q for k in ("explain", "report", "suspicious", "why", "समझाओ", "रिपोर्ट", "संदिग्ध", "क्यों", "hindi")):
        if report is not None:
            return VoiceQueryResponse(
                language=lang,
                intent="explain_report",
                action="explain_report",
                target_route=f"/report/{report.id}",
                reply_text=_format_report_explanation(report, lang),
                speech_lang_code=speech_code,
                suggested_prompts=["Open Image Analysis", "What is a Forensic Heatmap?"],
            )
        reply = (
            "अभी कोई जांच रिपोर्ट उपलब्ध नहीं है। कृपया पहले कोई फ़ोटो या वीडियो अपलोड करके विश्लेषण करें।"
            if lang == "hi"
            else "No completed verification report was found yet. Upload an image or video first so I can explain the results."
        )
        return VoiceQueryResponse(
            language=lang,
            intent="explain_report_empty",
            action="navigate",
            target_route="/image",
            reply_text=reply,
            speech_lang_code=speech_code,
        )

    # 3. Video analysis command
    if any(k in q for k in ("video", "deepfake video", "वीडियो")):
        action_type: Literal["trigger_analyze", "navigate"] = (
            "trigger_analyze" if any(k in q for k in ("analyze", "analyse", "check", "जांच", "करो")) else "navigate"
        )
        reply = (
            "वीडियो डीपफेक विश्लेषण शुरू कर रही हूँ। FFmpeg फ्रेम, टेम्पोरल फ्लिकर और ऑडियो-लिप सिंक की जांच की जाएगी।"
            if lang == "hi"
            else "Opening Video Deepfake Analysis. We extract frames with FFmpeg and inspect temporal consistency and audio-video sync."
        )
        return VoiceQueryResponse(
            language=lang,
            intent="analyze_video",
            action=action_type,
            target_route="/video",
            reply_text=reply,
            speech_lang_code=speech_code,
        )

    # 4. Photo / Image analysis command
    if any(k in q for k in ("photo", "image", "picture", "real or fake", "फोटो", "तस्वीर", "असली", "नकली")):
        action_type = (
            "trigger_analyze" if any(k in q for k in ("check", "analyze", "analyse", "upload", "जांच", "बताओ")) else "navigate"
        )
        reply = (
            "इमेज वेरिफिकेशन पेज पर जा रहे हैं। यह मेटाडेटा, C2PA, AI मॉडल और फॉरेंसिक हीटमैप की जांच करेगा।"
            if lang == "hi"
            else "Navigating to Image Verification. Upload a JPG, PNG, or WEBP photo to inspect AI patterns, C2PA provenance, and the forensic heatmap."
        )
        return VoiceQueryResponse(
            language=lang,
            intent="analyze_image",
            action=action_type,
            target_route="/image",
            reply_text=reply,
            speech_lang_code=speech_code,
        )

    # 5. Dashboard / Home / Reports navigation
    if any(k in q for k in ("dashboard", "history", "डैशबोर्ड", "इतिहास")):
        return VoiceQueryResponse(
            language=lang,
            intent="open_dashboard",
            action="navigate",
            target_route="/dashboard",
            reply_text="डैशबोर्ड खोल रही हूँ।" if lang == "hi" else "Opening the Verification Dashboard.",
            speech_lang_code=speech_code,
        )

    # 6. Educational Q&A about Deepfakes, Heatmaps, C2PA, and Limitations
    if any(k in q for k in ("heatmap", "ela", "हीटमैप")):
        reply = (
            "AI फॉरेंसिक हीटमैप Error Level Analysis और नॉइज़ वेरिएंस का उपयोग करके तस्वीर के उन हिस्सों को लाल/पीले रंग में दिखाता है जहाँ एडिटिंग या स्प्लाइसिंग के संकेत हैं।"
            if lang == "hi"
            else "The AI Forensic Heatmap combines Error Level Analysis (ELA) and spatial noise variance. Warm red/yellow regions highlight compression or noise inconsistencies compared to the rest of the image."
        )
    elif any(k in q for k in ("c2pa", "provenance", "metadata", "मेटाडेटा")):
        reply = (
            "C2PA कंटेंट क्रेडेंशियल्स डिजिटल मीडिया की उत्पत्ति और एडिटिंग इतिहास के बारे में मेटाडेटा प्रदान करते हैं। लेकिन सोशल मीडिया पर अपलोड करने से अक्सर यह डेटा हट जाता है।"
            if lang == "hi"
            else "C2PA Content Credentials embed provenance claims about how media was captured or edited. Note that social media platforms often strip EXIF and C2PA metadata upon re-encoding."
        )
    elif any(k in q for k in ("deepfake", "ai generated", "guarantee", "100%", "डीपफेक")):
        reply = (
            "डीपफेक चेहरे, आवाज़ या हावभाव को AI से बदलने वाली तकनीक है। हम फ्रेम-दर-फ्रेम पैटर्न, टेम्पोरल झिलमिलाहट और ऑडियो-लिप सिंक की जांच करते हैं, लेकिन कोई भी टूल 100% गारंटी नहीं दे सकता।"
            if lang == "hi"
            else "Deepfakes use neural networks to synthesize or swap faces and voices. VeriTrust AI analyzes neural artifacts, temporal flicker, metadata, and AV sync—while clearly noting that no AI can guarantee 100% authenticity."
        )
    else:
        reply = (
            "मैं VeriTrust AI असिस्टेंट हूँ। आप कह सकते हैं: 'इस फोटो की जांच करो', 'वीडियो एनालाइज करो', 'ह्यूमन वेरिफिकेशन शुरू करो', या 'मेरी रिपोर्ट हिंदी में समझाओ'।"
            if lang == "hi"
            else "I am the VeriTrust AI Assistant. Try saying: 'Check whether this photo is real or fake', 'Analyze this video', 'Start human verification', or 'Explain my verification report in Hindi'."
        )

    return VoiceQueryResponse(
        language=lang,
        intent="general_qa",
        action="none",
        reply_text=reply,
        speech_lang_code=speech_code,
        suggested_prompts=[
            "Check whether this photo is real or fake",
            "Analyze this video",
            "Start human verification",
            "Explain my verification report in Hindi",
        ],
    )
