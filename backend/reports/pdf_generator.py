"""ReportLab PDF Case File generator with embedded NetworkX graph snapshot."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Dict, List, Optional, Union
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from backend.models.schemas import (
    CaseFileReport,
    CaseFileResponse,
    IndicatorCategory,
    InvestigationGraphSection,
)
from backend.reports.json_export import unwrap_case_file_report
from backend.reports.timeline_generator import MISSING_DATE_LABEL

CATEGORY_COLORS: Dict[str, str] = {
    IndicatorCategory.DOMAIN.value: "#2563EB",
    IndicatorCategory.UPI_ID.value: "#059669",
    IndicatorCategory.PHONE_NUMBER.value: "#D97706",
    IndicatorCategory.SSL_CERTIFICATE.value: "#7C3AED",
    IndicatorCategory.PHISHING_KIT.value: "#DC2626",
    IndicatorCategory.TRACKING_ID.value: "#0891B2",
    IndicatorCategory.EMAIL.value: "#EA580C",
    IndicatorCategory.IP_ADDRESS.value: "#64748B",
    IndicatorCategory.HOSTING_PROVIDER.value: "#94A3B8",
}


def render_investigation_graph_png(graph_section: InvestigationGraphSection) -> bytes:
    """Render the investigation subgraph into a labeled PNG for Section E of the PDF."""
    graph_dto = graph_section.graph
    g = nx.DiGraph()
    for node in graph_dto.nodes:
        g.add_node(
            node.id,
            label=node.label,
            category=node.category.value,
            is_seed=node.is_seed,
        )
    for edge in graph_dto.edges:
        g.add_edge(
            edge.source,
            edge.target,
            rel=edge.relationship_type.value,
            pivot_followed=edge.pivot_followed,
        )

    node_count = g.number_of_nodes()
    fig_height = 5.4 if node_count > 18 else 4.8
    fig, ax = plt.subplots(figsize=(8.6, fig_height), dpi=170)
    ax.set_facecolor("#F8FAFC")

    if node_count == 0:
        ax.text(0.5, 0.5, "No graph nodes available", ha="center", va="center", fontsize=11)
        ax.axis("off")
    else:
        pos = nx.spring_layout(
            g,
            seed=42,
            k=2.1 / max(1.0, node_count ** 0.5),
            iterations=80,
        )

        strong_edges = [(u, v) for u, v, d in g.edges(data=True) if d.get("pivot_followed", True)]
        weak_edges = [(u, v) for u, v, d in g.edges(data=True) if not d.get("pivot_followed", True)]

        if strong_edges:
            nx.draw_networkx_edges(
                g, pos, edgelist=strong_edges, ax=ax,
                edge_color="#1E293B", width=1.4, alpha=0.82, arrows=True, arrowsize=11,
            )
        if weak_edges:
            nx.draw_networkx_edges(
                g, pos, edgelist=weak_edges, ax=ax,
                edge_color="#94A3B8", width=1.1, style="dashed", alpha=0.85, arrows=True, arrowsize=9,
            )

        node_colors: List[str] = []
        node_sizes: List[int] = []
        labels: Dict[str, str] = {}
        present_cats: set[str] = set()
        for nid, attrs in g.nodes(data=True):
            cat = attrs.get("category", "domain")
            present_cats.add(cat)
            node_colors.append(CATEGORY_COLORS.get(cat, "#334155"))
            node_sizes.append(560 if attrs.get("is_seed") else (280 if node_count > 22 else 360))
            raw_lbl = str(attrs.get("label", nid))
            labels[nid] = raw_lbl if len(raw_lbl) <= 22 else raw_lbl[:19] + "..."

        nx.draw_networkx_nodes(
            g, pos, ax=ax, node_color=node_colors, node_size=node_sizes,
            edgecolors="#0F172A", linewidths=1.1,
        )
        font_sz = 5.6 if node_count > 24 else 6.8
        nx.draw_networkx_labels(
            g,
            pos,
            labels=labels,
            ax=ax,
            font_size=font_sz,
            font_weight="bold",
            bbox=dict(boxstyle="round,pad=0.14", fc="#FFFFFF", ec="none", alpha=0.82),
        )
        legend_handles = [
            plt.Line2D(
                [0], [0], marker="o", color="w", label=cat.replace("_", " ").title(),
                markerfacecolor=CATEGORY_COLORS.get(cat, "#334155"), markersize=6.5,
            )
            for cat in sorted(present_cats)
        ]
        if legend_handles:
            ax.legend(
                handles=legend_handles,
                loc="upper center",
                bbox_to_anchor=(0.5, -0.02),
                ncol=min(5, len(legend_handles)),
                fontsize=6.5,
                frameon=False,
            )
        ax.set_title("Discovered Infrastructure Network (Solid = Pivot, Dashed = Contextual)", fontsize=9.5, pad=8)
        ax.axis("off")

    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=160)
    plt.close(fig)
    return buf.getvalue()


def _safe_p(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def _draw_footer(canvas: Any, doc: Any) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#475569"))
    canvas.drawString(
        doc.leftMargin,
        24,
        "SYNTHETIC INVESTIGATION DATA ONLY — No real individuals or live infrastructure.",
    )
    canvas.drawRightString(A4[0] - doc.rightMargin, 24, f"Page {doc.page}")
    canvas.restoreState()


def export_case_file_pdf(
    payload: Union[CaseFileResponse, CaseFileReport],
    output_path: Optional[Union[str, Path]] = None,
) -> bytes:
    """Render a formatted multi-section PDF investigation report from CaseFileReport."""
    report = unwrap_case_file_report(payload)
    ov = report.investigation_overview
    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.6 * inch,
        title=f"Case File {ov.case_id}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CaseTitle", parent=styles["Title"], fontSize=16, leading=20,
        textColor=colors.HexColor("#0F172A"), spaceAfter=4, alignment=0,
    )
    sub_style = ParagraphStyle(
        "CaseSub", parent=styles["Normal"], fontSize=9, leading=12,
        textColor=colors.HexColor("#475569"), spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "SectionHeading", parent=styles["Heading2"], fontSize=11.5, leading=15,
        textColor=colors.HexColor("#1E3A8A"), spaceBefore=12, spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"], fontSize=9, leading=13,
        textColor=colors.HexColor("#1E293B"), spaceAfter=5,
    )
    cell_style = ParagraphStyle(
        "TableCell", parent=styles["Normal"], fontSize=7.8, leading=10.5,
        textColor=colors.HexColor("#0F172A"),
    )
    cell_bold = ParagraphStyle(
        "TableHeader", parent=cell_style, fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story: List[Any] = []

    # Banner & Notice
    story.append(_safe_p(f"SCAM INFRASTRUCTURE CASE FILE: {ov.case_id}", title_style))
    story.append(_safe_p(report.synthetic_world_notice, sub_style))

    # Section A: Executive Summary
    story.append(_safe_p("A. Executive Summary", h2_style))
    story.append(_safe_p(report.executive_summary.headline, ParagraphStyle("BoldBody", parent=body_style, fontName="Helvetica-Bold")))
    story.append(_safe_p(report.executive_summary.seed_description, body_style))
    story.append(_safe_p(report.executive_summary.plain_language_summary, body_style))
    if report.executive_summary.key_fingerprints_found:
        fps = ", ".join(report.executive_summary.key_fingerprints_found)
        story.append(_safe_p(f"Key Technical Fingerprints: {fps}", body_style))
    story.append(_safe_p(f"Assessment: {report.executive_summary.overall_assessment}", body_style))
    story.append(_safe_p(f"Key Limitation: {report.executive_summary.key_limitation_note}", body_style))

    # Section B: Investigation Overview
    story.append(_safe_p("B. Investigation Overview", h2_style))
    cats_text = ", ".join(f"{k}: {v}" for k, v in ov.infrastructure_categories.items())
    overview_rows = [
        [_safe_p("Case ID", cell_style), _safe_p(ov.case_id, cell_style),
         _safe_p("Investigation ID", cell_style), _safe_p(ov.investigation_id, cell_style)],
        [_safe_p("Seed Indicator", cell_style), _safe_p(ov.seed_indicator, cell_style),
         _safe_p("Seed Category", cell_style), _safe_p(ov.seed_category.value, cell_style)],
        [_safe_p("Generated (UTC)", cell_style), _safe_p(ov.investigation_datetime.strftime("%Y-%m-%d %H:%M:%S UTC"), cell_style),
         _safe_p("Overall Confidence", cell_style), _safe_p(ov.overall_confidence.value, cell_style)],
        [_safe_p("Discovered Indicators", cell_style), _safe_p(str(ov.total_discovered_indicators), cell_style),
         _safe_p("Discovered Relationships", cell_style), _safe_p(str(ov.total_discovered_relationships), cell_style)],
        [_safe_p("Categories", cell_style), _safe_p(cats_text, cell_style), _safe_p("", cell_style), _safe_p("", cell_style)],
    ]
    ov_table = Table(overview_rows, colWidths=[1.3 * inch, 2.1 * inch, 1.45 * inch, 2.05 * inch])
    ov_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
        ("SPAN", (1, 4), (3, 4)),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(ov_table)

    # Section C: Evidence & Indicator Table
    story.append(_safe_p("C. Evidence and Indicator Table", h2_style))
    ev_data: List[List[Any]] = [[
        _safe_p("Rel ID", cell_bold),
        _safe_p("Connection", cell_bold),
        _safe_p("Type", cell_bold),
        _safe_p("Evidence", cell_bold),
        _safe_p("Confidence", cell_bold),
    ]]
    for row in report.evidence_table:
        conf_label = f"{row.confidence_level.value} ({row.confidence_score:.2f})\n{row.classification}"
        ev_data.append([
            _safe_p(row.supporting_relationship_id, cell_style),
            _safe_p(row.indicator_value, cell_style),
            _safe_p(row.relationship_type.value.replace("_", " "), cell_style),
            _safe_p(row.evidence_summary, cell_style),
            _safe_p(conf_label, cell_style),
        ])
    ev_table = Table(ev_data, colWidths=[0.65 * inch, 1.8 * inch, 1.1 * inch, 2.25 * inch, 1.1 * inch], repeatRows=1)
    ev_style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]
    for idx, row in enumerate(report.evidence_table, start=1):
        bg = colors.HexColor("#FEF3C7") if row.is_weak_context else colors.HexColor("#FFFFFF")
        ev_style_cmds.append(("BACKGROUND", (0, idx), (-1, idx), bg))
    ev_table.setStyle(TableStyle(ev_style_cmds))
    story.append(ev_table)

    # Section D: Infrastructure Relationship Analysis
    story.append(_safe_p("D. Infrastructure Relationship Analysis", h2_style))
    story.append(_safe_p(report.relationship_analysis.narrative, body_style))
    chains = report.relationship_analysis.pivot_chains
    for step in chains[:25]:
        story.append(_safe_p(
            f"{step.step_number}. [{step.confidence_level.value}] {step.from_indicator} -> {step.to_indicator}: "
            f"{step.plain_language_explanation}",
            body_style,
        ))
    if len(chains) > 25:
        story.append(_safe_p(
            f"... plus {len(chains) - 25} additional relationship step(s) documented in Section C (Evidence Table) and the JSON export.",
            sub_style,
        ))
    story.append(_safe_p(f"Contextual Boundaries: {report.relationship_analysis.weak_contextual_links_summary}", body_style))

    # Section E: Investigation Graph
    story.append(_safe_p("E. Investigation Graph", h2_style))
    png_bytes = render_investigation_graph_png(report.investigation_graph)
    story.append(RLImage(io.BytesIO(png_bytes), width=6.7 * inch, height=4.0 * inch))
    story.append(Spacer(1, 4))
    story.append(_safe_p(report.investigation_graph.visual_caption, sub_style))

    # Section F: Timeline
    story.append(_safe_p("F. Chronological Timeline", h2_style))
    tl_data: List[List[Any]] = [[
        _safe_p("Date", cell_bold),
        _safe_p("Record ID", cell_bold),
        _safe_p("Event Description", cell_bold),
    ]]
    for evt in report.timeline:
        date_display = evt.event_date if evt.event_date else MISSING_DATE_LABEL
        tl_data.append([
            _safe_p(date_display, cell_style),
            _safe_p(evt.supporting_record_id, cell_style),
            _safe_p(evt.event_description, cell_style),
        ])
    tl_table = Table(tl_data, colWidths=[1.5 * inch, 1.0 * inch, 4.4 * inch], repeatRows=1)
    tl_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tl_table)

    # Section G: Recommended Actions
    story.append(_safe_p("G. Recommended Next Steps for Investigators", h2_style))
    if report.recommended_actions:
        act_data: List[List[Any]] = [[
            _safe_p("ID / Priority", cell_bold),
            _safe_p("Recipient", cell_bold),
            _safe_p("Finding & Recommended Action", cell_bold),
            _safe_p("Indicators", cell_bold),
        ]]
        for act in report.recommended_actions:
            ids = act.supporting_indicator_ids
            ids_preview = ", ".join(ids[:6]) + (f" (+{len(ids) - 6} more)" if len(ids) > 6 else "")
            act_data.append([
                _safe_p(f"{act.action_id}\n({act.priority})", cell_style),
                _safe_p(act.suggested_recipient, cell_style),
                _safe_p(f"{act.finding_basis}\nAction: {act.recommended_action}", cell_style),
                _safe_p(ids_preview, cell_style),
            ])
        act_table = Table(act_data, colWidths=[0.85 * inch, 1.65 * inch, 3.1 * inch, 1.3 * inch], repeatRows=1)
        act_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(act_table)
    else:
        story.append(_safe_p("No actionable recommendations met the evidence threshold.", body_style))

    # Section H: Evidence Limitations and Confidence
    story.append(_safe_p("H. Evidence Limitations and Confidence", h2_style))
    lim = report.limitations_and_confidence
    story.append(_safe_p(f"Discovery Summary: {lim.indicators_discovered_summary}", body_style))
    story.append(_safe_p(f"Strong Evidence: {lim.strong_evidence_summary}", body_style))
    story.append(_safe_p(f"Weak Contextual Evidence: {lim.weak_evidence_summary}", body_style))
    for item in lim.unverified_information:
        story.append(_safe_p(f"- Unverified: {item}", body_style))
    for item in lim.non_attributable_conclusions:
        story.append(_safe_p(f"- Boundary: {item}", body_style))

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    pdf_bytes = buf.getvalue()

    if output_path is not None:
        dest = Path(output_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(pdf_bytes)

    return pdf_bytes
