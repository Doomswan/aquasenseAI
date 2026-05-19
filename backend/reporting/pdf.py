"""ReportLab PDF renderer — consumes ComplianceReport, writes a dark-themed operational report."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

<<<<<<< HEAD:Backend/reporting/pdf.py
from reporting.schema import ComplianceReport
=======
from backend.reporting.schema import ComplianceReport
>>>>>>> 4614cf521b8516070bebd6b6371fcb957b7e09e8:backend/reporting/pdf.py


DARK_BG = colors.HexColor("#0f172a")
PANEL_BG = colors.HexColor("#1e293b")
ACCENT = colors.HexColor("#38bdf8")
WARN = colors.HexColor("#f59e0b")
DANGER = colors.HexColor("#ef4444")
TEXT = colors.HexColor("#e2e8f0")
MUTED = colors.HexColor("#94a3b8")
GRID = colors.HexColor("#334155")


SEVERITY_COLORS = {
    "low": ACCENT,
    "moderate": WARN,
    "high": colors.HexColor("#fb923c"),
    "critical": DANGER,
}


def _styles() -> dict[str, ParagraphStyle]:
    """Return the dark-themed paragraph styles used across the PDF body."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title", parent=base["Title"], textColor=TEXT, fontSize=22, leading=26, alignment=0
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], textColor=ACCENT, fontSize=13, leading=16, spaceAfter=6
        ),
        "body": ParagraphStyle(
            "body", parent=base["BodyText"], textColor=TEXT, fontSize=10, leading=14
        ),
        "muted": ParagraphStyle(
            "muted", parent=base["BodyText"], textColor=MUTED, fontSize=9, leading=12
        ),
        "score": ParagraphStyle(
            "score", parent=base["Title"], textColor=TEXT, fontSize=48, leading=52, alignment=1
        ),
        "severity": ParagraphStyle(
            "severity", parent=base["Heading3"], textColor=TEXT, fontSize=13, leading=16, alignment=1
        ),
    }


def _draw_page_background(canvas, doc) -> None:
    """Fill every page with the dark slate background before content is drawn on top of it."""
    canvas.saveState()
    canvas.setFillColor(DARK_BG)
    canvas.rect(0, 0, doc.pagesize[0], doc.pagesize[1], fill=1, stroke=0)
    canvas.restoreState()


def _format_dt(dt) -> str:
    """Format a datetime for the PDF header in 'YYYY-MM-DD HH:MM UTC' form."""
    return dt.strftime("%Y-%m-%d %H:%M UTC")


def _header_block(report: ComplianceReport, styles) -> list:
    """Build the report header: title row plus facility/period metadata."""
    md = report.metadata
    table = Table(
        [
            [
                Paragraph("AquaSense Compliance Report", styles["title"]),
                Paragraph(
                    f"Facility <b>{md.facility_id}</b><br/>"
                    f"Period {_format_dt(md.start_period)} → {_format_dt(md.end_period)}<br/>"
                    f"Generated {_format_dt(md.generated_at)}",
                    styles["muted"],
                ),
            ]
        ],
        colWidths=[110 * mm, 70 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, GRID),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return [table, Spacer(1, 8 * mm)]


def _executive_summary_block(report: ComplianceReport, styles) -> list:
    """Build the executive summary: headline sentence plus stats grid."""
    summary = report.executive_summary
    stats = Table(
        [
            [
                Paragraph("Total readings", styles["muted"]),
                Paragraph("Total alerts", styles["muted"]),
                Paragraph("Compliance uptime", styles["muted"]),
            ],
            [
                Paragraph(f"<b>{summary.total_readings}</b>", styles["body"]),
                Paragraph(f"<b>{summary.total_alerts}</b>", styles["body"]),
                Paragraph(f"<b>{summary.compliance_uptime_pct:.1f}%</b>", styles["body"]),
            ],
        ],
        colWidths=[60 * mm, 60 * mm, 60 * mm],
    )
    stats.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PANEL_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, GRID),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, GRID),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )

    return [
        Paragraph("Executive summary", styles["h2"]),
        Paragraph(summary.headline, styles["body"]),
        Spacer(1, 4 * mm),
        stats,
        Spacer(1, 8 * mm),
    ]


def _risk_block(report: ComplianceReport, styles) -> list:
    """Build the risk score block: large numeric score plus severity + supporting facts."""
    risk = report.risk_summary
    severity_color = SEVERITY_COLORS.get(risk.severity, ACCENT)

    severity_hex = "#" + severity_color.hexval()[2:]
    score_cell = [
        Paragraph(f"{risk.score:.1f}", styles["score"]),
        Paragraph(f"<font color='{severity_hex}'>{risk.severity.upper()}</font>", styles["severity"]),
        Paragraph("/ 100 risk", styles["muted"]),
    ]

    facts = [
        ["Highest-risk parameter", (risk.highest_risk_parameter or "—").upper()],
        ["Trend direction", risk.trend_direction],
        ["Peak risk timestamp", _format_dt(risk.peak_timestamp) if risk.peak_timestamp else "—"],
        ["Mean risk (window)", f"{report.aggregates.mean_risk_score:.1f}"],
        ["Peak risk (window)", f"{report.aggregates.peak_risk_score:.1f}"],
    ]
    facts_table = Table(facts, colWidths=[55 * mm, 55 * mm])
    facts_table.setStyle(
        TableStyle(
            [
                ("TEXTCOLOR", (0, 0), (0, -1), MUTED),
                ("TEXTCOLOR", (1, 0), (1, -1), TEXT),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, GRID),
            ]
        )
    )

    layout = Table(
        [[score_cell, facts_table]],
        colWidths=[60 * mm, 120 * mm],
    )
    layout.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), PANEL_BG),
                ("BOX", (0, 0), (0, 0), 0.5, GRID),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )

    return [
        Paragraph("Risk score", styles["h2"]),
        layout,
        Spacer(1, 8 * mm),
    ]


def _chart_block(report: ComplianceReport, styles) -> list:
    """Embed the all-parameter chart full-width with a short legend caption."""
    if not report.hero_chart_path:
        return [
            Paragraph("Hero chart", styles["h2"]),
            Paragraph("Chart unavailable for this report.", styles["muted"]),
        ]
    image = Image(report.hero_chart_path, width=180 * mm, height=118 * mm)
    image.hAlign = "CENTER"
    caption = (
        "All monitored parameters are shown. Dashed red lines mark legal consent limits; "
        "amber bands show warning zones. A starred panel marks the highest-risk parameter when available."
    )
    return [
        Paragraph("Reporting window", styles["h2"]),
        image,
        Spacer(1, 3 * mm),
        Paragraph(caption, styles["muted"]),
    ]


def _parameter_summary_block(report: ComplianceReport, styles) -> list:
    """Build a compact all-parameter min/mean/max table for the reporting window."""
    labels = {
        "ph": "pH",
        "cod": "COD",
        "bod": "BOD",
        "tss": "TSS",
        "temperature": "Temperature",
        "toxicity": "Toxicity",
    }

    def fmt(value) -> str:
        return "-" if value is None else f"{value:.2f}"

    rows = [["Parameter", "Min", "Mean", "Max"]]
    for parameter, stats in report.aggregates.per_parameter.items():
        rows.append([
            labels.get(parameter, parameter.upper()),
            fmt(stats.minimum),
            fmt(stats.mean),
            fmt(stats.maximum),
        ])

    table = Table(rows, colWidths=[60 * mm, 40 * mm, 40 * mm, 40 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PANEL_BG),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#111827")),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("TEXTCOLOR", (0, 0), (-1, 0), ACCENT),
                ("BOX", (0, 0), (-1, -1), 0.5, GRID),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, GRID),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    return [
        Paragraph("Parameter summary", styles["h2"]),
        table,
        Spacer(1, 8 * mm),
    ]


def render_pdf(report: ComplianceReport, output_path: Path) -> Path:
    """
    Render the ComplianceReport to a dark-themed PDF on disk and return the path.

    The renderer touches only the DTO — no database access, no recomputation. Pagination is
    handled by ReportLab's flowables, so longer captions or future sections will reflow
    automatically without clipping the hero chart.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    styles = _styles()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"AquaSense report {report.metadata.facility_id}",
    )

    story: list = []
    story.extend(_header_block(report, styles))
    story.extend(_executive_summary_block(report, styles))
    story.extend(_risk_block(report, styles))
    story.extend(_parameter_summary_block(report, styles))
    story.extend(_chart_block(report, styles))

    doc.build(story, onFirstPage=_draw_page_background, onLaterPages=_draw_page_background)
    return output_path
