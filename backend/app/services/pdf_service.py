import io
import os
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    HRFlowable,
    KeepTogether,
)

logger = logging.getLogger(__name__)

# Base directory for storing generated certificates
CERTIFICATES_DIR = Path(__file__).resolve().parent.parent.parent / "generated_certificates"


def ensure_certificates_dir() -> Path:
    """
    Ensure the generated_certificates directory exists.
    """
    CERTIFICATES_DIR.mkdir(parents=True, exist_ok=True)
    return CERTIFICATES_DIR


def format_date_display(date_val: Any) -> str:
    """
    Format a date or datetime into a human-readable display string.
    """
    if not date_val:
        return "N/A"
    if isinstance(date_val, datetime):
        return date_val.strftime("%d %B %Y, %I:%M %p UTC")
    if isinstance(date_val, str):
        # Try parsing ISO or YYYY-MM-DD
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(date_val.split(".")[0], fmt)
                if "%H" in fmt:
                    return dt.strftime("%d %B %Y, %I:%M %p")
                return dt.strftime("%d %B %Y")
            except ValueError:
                pass
        return date_val
    return str(date_val)


def generate_certificate_pdf(
    cert_data: Dict[str, Any],
    qr_buffer: io.BytesIO,
    output_path: Optional[str] = None,
) -> str:
    """
    Generate a professional A4 PDF Delay Certificate using ReportLab.
    
    :param cert_data: Dictionary containing certificate details:
                      certificate_id, transport_type, transport_number,
                      source, destination, journey_date, scheduled_arrival,
                      actual_arrival, delay_minutes, status, issued_at,
                      verification_code, verification_url, passenger_name.
    :param qr_buffer: BytesIO buffer containing the generated QR code PNG.
    :param output_path: Optional path to save the PDF. If None, saves to default directory.
    :return: Absolute path string of the generated PDF.
    """
    try:
        ensure_certificates_dir()
        cert_id = cert_data.get("certificate_id", "TDC-UNKNOWN")
        
        if output_path is None:
            output_file = CERTIFICATES_DIR / f"{cert_id}.pdf"
        else:
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)

        target_path_str = str(output_file.resolve())

        # Create Document (A4 size: 595.27 x 841.89 points)
        doc = SimpleDocTemplate(
            target_path_str,
            pagesize=A4,
            leftMargin=40,
            rightMargin=40,
            topMargin=36,
            bottomMargin=36,
        )

        styles = getSampleStyleSheet()

        # Custom typography styles
        brand_style = ParagraphStyle(
            "BrandHeader",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#0D9488"),  # Teal accent
            alignment=1,  # Center
            spaceAfter=2,
        )

        title_style = ParagraphStyle(
            "CertTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#0F172A"),  # Slate 900
            alignment=1,  # Center
            spaceAfter=4,
        )

        subtitle_style = ParagraphStyle(
            "CertSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#475569"),  # Slate 600
            alignment=1,  # Center
            spaceAfter=12,
        )

        label_style = ParagraphStyle(
            "FieldLabel",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#334155"),
        )

        val_style = ParagraphStyle(
            "FieldValue",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#0F172A"),
        )

        val_bold_style = ParagraphStyle(
            "FieldValueBold",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#0F172A"),
        )

        delay_val_style = ParagraphStyle(
            "DelayValue",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=colors.HexColor("#B91C1C"),  # Red 700
        )

        verified_badge_style = ParagraphStyle(
            "VerifiedBadge",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#047857"),  # Emerald 700
        )

        qr_text_style = ParagraphStyle(
            "QRText",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=4,
        )

        qr_subtext_style = ParagraphStyle(
            "QRSubText",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#64748B"),
        )

        url_text_style = ParagraphStyle(
            "UrlText",
            parent=styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#0284C7"),
        )

        footer_style = ParagraphStyle(
            "CertFooter",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=11,
            textColor=colors.HexColor("#64748B"),
            alignment=1,  # Center
        )

        story = []

        # 1. Header Banner & Title
        story.append(Paragraph("SMART TRANSPORT DELAY VERIFICATION SYSTEM", brand_style))
        story.append(Paragraph("TRANSPORT DELAY CERTIFICATE", title_style))
        story.append(Paragraph("System-Generated Verified Transport Delay Report", subtitle_style))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#CBD5E1"), spaceAfter=14))

        # 2. Metadata Box (Certificate ID, Issue Date, Status)
        issued_date_str = format_date_display(cert_data.get("issued_at", datetime.now(timezone.utc)))
        status_text = str(cert_data.get("status", "VERIFIED")).upper()

        meta_table_data = [
            [
                Paragraph(f"<b>Certificate ID:</b> <font color='#0F172A'>{cert_id}</font>", val_style),
                Paragraph(f"<b>Status:</b> <font color='#047857'><b>{status_text}</b></font>", val_style),
            ],
            [
                Paragraph(f"<b>Issued Date & Time:</b> {issued_date_str}", val_style),
                Paragraph(f"<b>Security Hash:</b> <font color='#64748B'>{cert_data.get('verification_code', 'N/A')[:16]}...</font>", val_style),
            ],
        ]
        meta_table = Table(meta_table_data, colWidths=[270, 245])
        meta_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#E2E8F0")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 14))

        # 3. Main Journey & Delay Details Card
        t_type = str(cert_data.get("transport_type", "Train")).capitalize()
        t_number = str(cert_data.get("transport_number", cert_data.get("route_number", "N/A")))
        src = str(cert_data.get("source", "N/A"))
        dst = str(cert_data.get("destination", "N/A"))
        j_date = format_date_display(cert_data.get("journey_date", "N/A"))
        sched_time = str(cert_data.get("scheduled_arrival", cert_data.get("scheduled_time", "N/A")))
        act_time = str(cert_data.get("actual_arrival", cert_data.get("actual_time", "N/A")))
        delay_mins = cert_data.get("delay_minutes", 0)
        passenger = cert_data.get("passenger_name") or "Valued Passenger"

        # Format times nicely if they are ISO strings
        if isinstance(sched_time, datetime):
            sched_time = sched_time.strftime("%I:%M %p")
        elif "T" in sched_time or " " in sched_time:
            try:
                for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
                    try:
                        sched_time = datetime.strptime(sched_time, fmt).strftime("%I:%M %p")
                        break
                    except ValueError:
                        pass
            except Exception:
                pass

        if isinstance(act_time, datetime):
            act_time = act_time.strftime("%I:%M %p")
        elif "T" in act_time or " " in act_time:
            try:
                for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
                    try:
                        act_time = datetime.strptime(act_time, fmt).strftime("%I:%M %p")
                        break
                    except ValueError:
                        pass
            except Exception:
                pass

        journey_rows = [
            [Paragraph("Passenger Name", label_style), Paragraph(passenger, val_style)],
            [Paragraph("Transport Service", label_style), Paragraph(f"<b>{t_type} {t_number}</b>", val_bold_style)],
            [Paragraph("Route", label_style), Paragraph(f"<b>{src}</b> → <b>{dst}</b>", val_bold_style)],
            [Paragraph("Journey Date", label_style), Paragraph(j_date, val_style)],
            [Paragraph("Scheduled Arrival", label_style), Paragraph(sched_time, val_style)],
            [Paragraph("Actual Arrival", label_style), Paragraph(act_time, val_style)],
            [
                Paragraph("Confirmed Delay", label_style),
                Paragraph(f"<b>{delay_mins} Minutes</b>", delay_val_style),
            ],
            [
                Paragraph("Verification Status", label_style),
                Paragraph(f"<b>{status_text}</b>", verified_badge_style),
            ],
        ]

        journey_table = Table(journey_rows, colWidths=[180, 335])
        journey_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFFFFF")),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.HexColor("#F8FAFC"), colors.HexColor("#FFFFFF")]),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ]))
        story.append(journey_table)
        story.append(Spacer(1, 14))

        # 4. QR Code & Verification Section
        qr_buffer.seek(0)
        qr_image = Image(qr_buffer, width=1.4 * inch, height=1.4 * inch)
        v_url = cert_data.get("verification_url", f"http://127.0.0.1:8000/api/verify/{cert_id}")

        verification_info_flowables = [
            Paragraph("Scan QR code to verify this certificate.", qr_text_style),
            Paragraph(
                "Use any mobile camera or QR code scanner to independently authenticate this report on the official verification portal.",
                qr_subtext_style,
            ),
            Spacer(1, 4),
            Paragraph(f"<b>Verification Endpoint:</b>", qr_subtext_style),
            Paragraph(v_url, url_text_style),
            Spacer(1, 4),
            Paragraph(
                f"<b>Full Verification Token:</b> <font color='#475569'>{cert_data.get('verification_code', 'N/A')}</font>",
                qr_subtext_style,
            ),
        ]

        qr_layout_table = Table(
            [[verification_info_flowables, qr_image]],
            colWidths=[375, 140],
        )
        qr_layout_table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (1, 0), (1, 0), "CENTER"),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ]))

        story.append(KeepTogether([
            qr_layout_table,
            Spacer(1, 16),
            HRFlowable(width="100%", thickness=0.8, color=colors.HexColor("#CBD5E1"), spaceAfter=10),
            Paragraph(
                "This is a system-generated transport delay verification report based on the transport data available to the system. "
                "It is not an official railway/government certificate unless issued or endorsed by the relevant authority.",
                footer_style,
            ),
        ]))

        # Build document
        doc.build(story)
        logger.info(f"Generated delay certificate PDF for {cert_id} at {target_path_str}")
        return target_path_str

    except Exception as e:
        logger.error(f"Error generating PDF certificate: {e}", exc_info=True)
        raise RuntimeError(f"PDF generation failed: {e}") from e
