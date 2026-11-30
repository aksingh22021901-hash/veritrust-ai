"""Generate downloadable forensic verification PDF reports using ReportLab."""

import io
import json
from typing import Any, Dict
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.verification import VerificationRecord


def build_verification_pdf(record: VerificationRecord) -> bytes:
    """Render a structured forensic PDF report for any verification record."""
    try:
        payload: Dict[str, Any] = json.loads(record.report_json)
    except Exception:
        payload = {}

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"VeriTrust AI Report - {record.id}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VeriTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    sub_style = ParagraphStyle(
        "VeriSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "VeriH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "VeriBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1e293b"),
    )

    elements = []
    elements.append(Paragraph("VeriTrust AI — Forensic Verification Report", title_style))
    elements.append(
        Paragraph(
            f"Report ID: <b>{record.id}</b> &nbsp;|&nbsp; Media Type: <b>{record.media_type.upper()}</b> "
            f"&nbsp;|&nbsp; Created: <b>{record.created_at.strftime('%Y-%m-%d %H:%M UTC')}</b>",
            sub_style,
        )
    )

    # Summary Table
    summary_rows = [
        ["Final Classification", str(record.prediction)],
        ["Confidence Score", f"{record.confidence_score:.1f}%"],
        ["Analyzed File / Session", record.filename or record.id],
        ["SHA-256 Digest", record.file_sha256[:32] + "..." if record.file_sha256 else "N/A (Live Session)"],
        ["Processing Time", f"{record.processing_ms} ms"],
    ]
    summary_table = Table(summary_rows, colWidths=[48 * mm, 122 * mm])
    summary_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(summary_table)
    elements.append(Spacer(1, 8))

    # Technical Explanation
    explanation = payload.get("explanation") or payload.get("disclaimer") or "No narrative explanation recorded."
    elements.append(Paragraph("Technical Explanation", h2_style))
    elements.append(Paragraph(str(explanation), body_style))

    # Provenance (if present)
    prov = payload.get("provenance")
    if isinstance(prov, dict):
        elements.append(Paragraph("Digital Provenance & Metadata (EXIF / C2PA)", h2_style))
        prov_rows = [
            ["EXIF Present", str(prov.get("has_exif", False))],
            ["Camera Make / Model", f"{prov.get('camera_make') or 'N/A'} {prov.get('camera_model') or ''}".strip()],
            ["Software / AI Tag", str(prov.get("ai_software_signature") or prov.get("software") or "None detected")],
            ["C2PA Content Credentials", str(prov.get("c2pa_status", "Not Found"))],
        ]
        t_prov = Table(prov_rows, colWidths=[48 * mm, 122 * mm])
        t_prov.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f8fafc")),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(t_prov)

    # Indicators
    indicators = payload.get("indicators") or []
    if indicators:
        elements.append(Paragraph("Detection Indicators", h2_style))
        ind_rows = [["Indicator", "Category", "Severity", "Summary"]]
        for ind in indicators[:10]:
            ind_rows.append(
                [
                    Paragraph(str(ind.get("name", "")), body_style),
                    str(ind.get("category", "")),
                    str(ind.get("severity", "")).upper(),
                    Paragraph(str(ind.get("summary", "")), body_style),
                ]
            )
        t_ind = Table(ind_rows, colWidths=[42 * mm, 24 * mm, 22 * mm, 82 * mm])
        t_ind.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(t_ind)

    # Limitations & Integrity Notice
    limitations = payload.get("limitations") or [
        "No AI detection model can guarantee 100% authenticity.",
        "Results distinguish detected forensic evidence from cryptographic provenance.",
    ]
    elements.append(Paragraph("Limitations & Methodology Notice", h2_style))
    for lim in limitations:
        elements.append(Paragraph(f"• {lim}", body_style))

    doc.build(elements)
    return buf.getvalue()
