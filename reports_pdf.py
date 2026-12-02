"""
PRJ 240: ESG Campus Electricity Monitoring System
Monthly PDF Report Generator

Generates executive institutional monthly energy, cost, and Scope 2 carbon
footprint compliance reports using ReportLab.
"""

import io
import os
from datetime import datetime
import calculations

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# ---------------------------------------------------------------------------
# FONT REGISTRATION (TrueType with fallback to Helvetica)
# ---------------------------------------------------------------------------
FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"

FONT_CANDIDATES = [
    ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf", "SegoeUI"),
    ("C:/Windows/Fonts/calibri.ttf", "C:/Windows/Fonts/calibrib.ttf", "Calibri"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf", "Arial"),
]

for reg_path, bold_path, fname in FONT_CANDIDATES:
    if os.path.exists(reg_path) and os.path.exists(bold_path):
        try:
            pdfmetrics.registerFont(TTFont(fname, reg_path))
            pdfmetrics.registerFont(TTFont(f"{fname}-Bold", bold_path))
            FONT_REGULAR = fname
            FONT_BOLD = f"{fname}-Bold"
            break
        except Exception:
            continue


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas for adding accurate 'Page X of Y' and institutional footers."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont(FONT_REGULAR, 8)
        self.setFillColor(colors.HexColor("#64748b"))

        # Footer line
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)
        self.line(36, 32, 559, 32)

        # Footer text
        footer_text = "PRJ 240 — ESG Campus Electricity Monitoring System | Academic Prototype Monthly Report"
        page_text = f"Page {self._pageNumber} of {page_count}"
        self.drawString(36, 20, footer_text)
        self.drawRightString(559, 20, page_text)
        self.restoreState()


def generate_monthly_pdf(summary_data, zone_distribution, active_dataset=None, month="September", year="2026", username="Administrator", user_role="Administrator"):
    """
    Generate an executive monthly ESG electricity report in PDF format.
    
    Parameters:
        summary_data (dict): KPI summary from calculations.get_kpi_summary()
        zone_distribution (dict): Zone breakdown from calculations.calculate_zone_distribution_dynamic()
        active_dataset (dict): Metadata of active dataset from database.get_active_dataset_metadata()
        month (str): Reporting month (e.g. 'September')
        year (str): Reporting year (e.g. '2026')
        username (str): Generating user username
        user_role (str): Generating user role (e.g. 'Administrator' or 'Viewer')
        
    Returns:
        bytes: Raw PDF file bytes
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=30,
        bottomMargin=38
    )

    styles = getSampleStyleSheet()

    # Custom typography styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName=FONT_BOLD,
        fontSize=16,
        leading=20,
        textColor=colors.HexColor('#0f172a'),
        spaceAfter=2
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName=FONT_REGULAR,
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor('#047857'),
        spaceAfter=8
    )

    section_heading = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName=FONT_BOLD,
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#1e293b'),
        spaceBefore=8,
        spaceAfter=5
    )

    cell_style = ParagraphStyle(
        'CellText',
        parent=styles['Normal'],
        fontName=FONT_REGULAR,
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor('#1e293b')
    )

    cell_bold = ParagraphStyle(
        'CellBold',
        parent=styles['Normal'],
        fontName=FONT_BOLD,
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor('#0f172a')
    )

    header_cell = ParagraphStyle(
        'HeaderCell',
        parent=styles['Normal'],
        fontName=FONT_BOLD,
        fontSize=8,
        leading=10.5,
        textColor=colors.white
    )

    callout_text = ParagraphStyle(
        'CalloutText',
        parent=styles['Normal'],
        fontName=FONT_REGULAR,
        fontSize=7.5,
        leading=10.5,
        textColor=colors.HexColor('#334155')
    )

    story = []

    # 1. Header Banner & Title
    story.append(Paragraph("PRJ 240: ESG Campus Electricity Monitoring System", title_style))
    story.append(Paragraph("Monthly Institutional Electricity Telemetry & Illustrative Scope 2 Decarbonization Report", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#047857"), spaceBefore=0, spaceAfter=8))

    # 2. Metadata Information Block
    kpis = summary_data.get("kpis", {})
    tot_kwh = float(kpis.get("total_usage", {}).get("value", 0.0))
    daily_avg = float(kpis.get("daily_average", {}).get("value", 0.0))
    monthly_cost = float(kpis.get("monthly_cost", {}).get("value", 0.0))
    carbon_val = float(kpis.get("carbon_footprint", {}).get("value", 0.0))
    cal_days = max(1, summary_data.get("calendar_days", 30))

    dataset_name = (active_dataset.get("dataset_name") if active_dataset else "Campus Baseline Telemetry")
    dataset_source = (active_dataset.get("data_source_type") if active_dataset else "SQLite Database")
    generated_at = datetime.now().strftime("%d-%b-%Y %I:%M %p")

    meta_table_data = [
        [
            Paragraph("<b>Reporting Period:</b>", cell_style),
            Paragraph(f"{month} {year}", cell_bold),
            Paragraph("<b>Generated By:</b>", cell_style),
            Paragraph(f"{username} ({str(user_role).capitalize()})", cell_bold)
        ],
        [
            Paragraph("<b>Active Dataset:</b>", cell_style),
            Paragraph(f"{dataset_name} ({dataset_source})", cell_style),
            Paragraph("<b>Generated At:</b>", cell_style),
            Paragraph(generated_at, cell_style)
        ],
        [
            Paragraph("<b>Accounting Standard:</b>", cell_style),
            Paragraph("Central Electricity Authority (CEA) Scope 2", cell_style),
            Paragraph("<b>Tariff & Emission Factor:</b>", cell_style),
            Paragraph("Rs. 8.00/kWh | 0.82 kg CO<sub>2</sub>e/kWh", cell_style)
        ]
    ]

    meta_table = Table(meta_table_data, colWidths=[105, 175, 95, 148])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # 3. Primary KPI Summary Cards
    story.append(Paragraph("1. Institutional Energy & Environmental Performance Indicators", section_heading))

    kpi_card_data = [
        [
            Paragraph("<b>Total Campus Consumption</b>", ParagraphStyle('K1', fontName=FONT_BOLD, fontSize=8, textColor=colors.HexColor('#047857'))),
            Paragraph("<b>Daily Average Usage</b>", ParagraphStyle('K2', fontName=FONT_BOLD, fontSize=8, textColor=colors.HexColor('#0284c7'))),
            Paragraph("<b>Estimated Monthly Cost</b>", ParagraphStyle('K3', fontName=FONT_BOLD, fontSize=8, textColor=colors.HexColor('#b45309'))),
            Paragraph("<b>Scope 2 Carbon Emissions</b>", ParagraphStyle('K4', fontName=FONT_BOLD, fontSize=8, textColor=colors.HexColor('#1e293b')))
        ],
        [
            Paragraph(f"<font size=12><b>{tot_kwh:,.1f}</b></font> <font size=7.5>kWh</font>", cell_style),
            Paragraph(f"<font size=12><b>{daily_avg:,.1f}</b></font> <font size=7.5>kWh/day</font>", cell_style),
            Paragraph(f"<font size=12><b>Rs. {monthly_cost:,.2f}</b></font>", cell_style),
            Paragraph(f"<font size=12><b>{carbon_val:,.2f}</b></font> <font size=7.5>MT CO<sub>2</sub>e</font>", cell_style)
        ],
        [
            Paragraph("Simulated electricity consumption across 5 campus functional zones (academic prototype telemetry).", callout_text),
            Paragraph(f"Average daily consumption across {cal_days} calendar days.", callout_text),
            Paragraph("Configurable illustrative tariff model (Rs. 8.00 / kWh).", callout_text),
            Paragraph("Illustrative India CEA grid emissions factor (0.82 kg CO2e/kWh).", callout_text)
        ]
    ]

    kpi_table = Table(kpi_card_data, colWidths=[130, 130, 130, 133])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#ecfdf5')),
        ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f0f9ff')),
        ('BACKGROUND', (2, 0), (2, -1), colors.HexColor('#fffbeb')),
        ('BACKGROUND', (3, 0), (3, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 8))

    # 4. Zone-by-Zone Consumption Breakdown Table
    story.append(Paragraph("2. Campus Functional Zone Distribution & Sub-Metering Breakdown", section_heading))

    raw_zones = zone_distribution.get("zones", [])
    # Sort zones by consumption descending
    zones = sorted(raw_zones, key=lambda z: float(z.get("kwh", z.get("monthly_kwh", 0.0))), reverse=True)

    zone_rows = [
        [
            Paragraph("Zone Code", header_cell),
            Paragraph("Zone / Facility Name", header_cell),
            Paragraph("Monthly Usage (kWh)", header_cell),
            Paragraph("Daily Avg (kWh)", header_cell),
            Paragraph("Campus Share (%)", header_cell),
            Paragraph("ESG Priority", header_cell)
        ]
    ]

    for z in zones:
        kwh = float(z.get("kwh", z.get("monthly_kwh", 0.0)))
        pct = float(z.get("percentage", 0.0))
        daily = float(z.get("daily_kwh", round(kwh / cal_days, 1)))
        z_name = z.get("name", z.get("zone_code", ""))
        z_code = z.get("zone_code", "").upper()

        if pct >= 25.0:
            priority_label = "High Priority"
        elif pct >= 15.0:
            priority_label = "Medium Priority"
        else:
            priority_label = "Baseline Monitored"

        zone_rows.append([
            Paragraph(f"<b>{z_code}</b>", cell_style),
            Paragraph(z_name, cell_style),
            Paragraph(f"{kwh:,.1f}", cell_style),
            Paragraph(f"{daily:,.1f}", cell_style),
            Paragraph(f"{pct:.1f}%", cell_bold),
            Paragraph(priority_label, cell_style)
        ])

    # Total row
    zone_rows.append([
        Paragraph("<b>TOTAL</b>", cell_bold),
        Paragraph("<b>Campus Consolidated</b>", cell_bold),
        Paragraph(f"<b>{tot_kwh:,.1f}</b>", cell_bold),
        Paragraph(f"<b>{daily_avg:,.1f}</b>", cell_bold),
        Paragraph("<b>100.0%</b>", cell_bold),
        Paragraph("<b>Synchronized</b>", cell_bold)
    ])

    zone_table = Table(zone_rows, colWidths=[65, 168, 85, 75, 65, 65])
    zone_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#047857')),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#f1f5f9')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(zone_table)

    # Clean Page Break -> Guarantees exact 2 pages without overflow
    story.append(PageBreak())

    # -----------------------------------------------------------------------
    # PAGE 2: ESG INTERVENTIONS, IMPACT SUMMARY & AUDIT DISCLAIMER
    # -----------------------------------------------------------------------

    story.append(Paragraph("3. Recommended ESG Interventions & Energy Conservation Pathways", section_heading))

    active_id = active_dataset.get("dataset_id", active_dataset.get("id")) if active_dataset else None
    esg_data = calculations.calculate_esg_interventions(dataset_id=active_id)
    s1 = esg_data["s1"]
    s2 = esg_data["s2"]
    s3 = esg_data["s3"]
    s4 = esg_data["s4"]
    cons = esg_data["consolidated_efficiency"]
    comb = esg_data["combined_potential"]

    recs_data = [
        [
            Paragraph("Pillar", header_cell),
            Paragraph("Target Facility / System", header_cell),
            Paragraph("Recommended Intervention", header_cell),
            Paragraph("Estimated Monthly Savings", header_cell),
            Paragraph("Annual Carbon Impact", header_cell)
        ],
        [
            Paragraph("<b>[E] Efficiency</b>", cell_style),
            Paragraph("Science & Computer Labs", cell_style),
            Paragraph("Automated workstation power policies across 350+ PCs (illustrative scenario) and master bench cutoffs post 5:00 PM.", cell_style),
            Paragraph(f"~{s1['kwh']:,} kWh/mo (Rs. {s1['cost']:,}/mo)", cell_bold),
            Paragraph(f"High (-{s1['ann_co2']:.1f} MT CO<sub>2</sub>e/yr)", cell_style)
        ],
        [
            Paragraph("<b>[E] Scheduling</b>", cell_style),
            Paragraph("Academic & Admin Blocks", cell_style),
            Paragraph("Smart scheduling of HVAC chillers and lighting aligned with institutional lecture timetables.", cell_style),
            Paragraph(f"~{s2['kwh']:,} kWh/mo (Rs. {s2['cost']:,}/mo)", cell_bold),
            Paragraph(f"Moderate (-{s2['ann_co2']:.1f} MT CO<sub>2</sub>e/yr)", cell_style)
        ],
        [
            Paragraph("<b>[E] Retrofit</b>", cell_style),
            Paragraph("Hostels & Central Library", cell_style),
            Paragraph("LED lighting retrofits with PIR occupancy sensors in residential corridors and reading halls.", cell_style),
            Paragraph(f"~{s3['kwh']:,} kWh/mo (Rs. {s3['cost']:,}/mo)", cell_bold),
            Paragraph(f"Moderate (-{s3['ann_co2']:.1f} MT CO<sub>2</sub>e/yr)", cell_style)
        ],
        [
            Paragraph("<b>[E] Solar PV</b>", cell_style),
            Paragraph("Campus Rooftops", cell_style),
            Paragraph("Configurable illustrative 50 kWp grid-tied rooftop Solar PV scenario offsetting daytime peak loads (separate generation).", cell_style),
            Paragraph(f"~{s4['kwh']:,} kWh/mo (Rs. {s4['cost']:,}/mo)", cell_bold),
            Paragraph(f"High (-{s4['ann_co2']:.1f} MT CO<sub>2</sub>e/yr)", cell_style)
        ],
        [
            Paragraph("<b>[G] Governance</b>", cell_style),
            Paragraph("Campus Administration", cell_style),
            Paragraph("Student Green Audit Committee, facility-level energy accounting and monthly review protocols.", cell_style),
            Paragraph("Behavioral (~3-5%)", cell_bold),
            Paragraph("Institutional Policy Awareness", cell_style)
        ]
    ]

    recs_table = Table(recs_data, colWidths=[65, 115, 168, 90, 85])
    recs_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(recs_table)
    story.append(Spacer(1, 8))

    # Impact Summary Box
    summary_impact_text = (
        "<b>Consolidated Conservation Potential:</b> Operational energy efficiency interventions (Labs, Academic, "
        f"Hostels) represent an illustrative monthly conservation potential of <b>~{cons['kwh_mo']:,} kWh/month</b> "
        f"(Rs. {cons['cost_mo']:,}/month cost reduction, ~{cons['co2_mo']:.2f} MT CO<sub>2</sub>e/month abatement). The 50 kWp rooftop solar PV "
        f"renewable energy scenario generates an additional <b>~{s4['kwh']:,} kWh/month</b> clean electricity offset "
        f"(Rs. {s4['cost']:,}/month cost reduction, ~{s4['mo_co2']:.2f} MT CO<sub>2</sub>e/month abatement). Combined total potential: "
        f"~{comb['kwh_mo']:,} kWh/month and ~{comb['co2_ann']:.1f} MT CO<sub>2</sub>e/year avoided emissions (illustrative scenario modeling)."
    )
    summary_box = Table([[Paragraph(summary_impact_text, callout_text)]], colWidths=[523])
    summary_box.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f0fdf4')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#bbf7d0')),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(summary_box)
    story.append(Spacer(1, 8))

    # Academic Prototype & Methodology Disclaimer Box
    disclaimer_text = (
        "<b>Academic Prototype & Methodology Disclosure:</b> This report is generated by the PRJ 240 ESG Campus "
        "Electricity Monitoring System for academic research and evaluation purposes under the project title "
        "<i>'Development of Systems for Effective Environmental, Social and Governance (ESG) Intervention in Higher Education'</i>. "
        "All electricity consumption values are derived from canonical SQLite interval records representing synthetically generated "
        "electricity observations used for academic prototype evaluation. Commercial educational tariff (Rs. 8.00 / kWh), "
        "Scope 2 emission factor (0.82 kg CO<sub>2</sub>e / kWh), and rooftop solar PV capacity represent configurable "
        "illustrative assumptions for institutional modeling."
    )
    disclaimer_box = Table([[Paragraph(disclaimer_text, callout_text)]], colWidths=[523])
    disclaimer_box.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(disclaimer_box)
    story.append(Spacer(1, 8))

    # Verification & Signature Footer Box
    compliance_text = (
        f"<b>Authentication & Audit Log:</b> Generated by authenticated user <b>{username}</b> ({str(user_role).capitalize()}) on "
        f"<b>{generated_at}</b>. Audit record logged in SQLite system logs (Table: audit_logs). Scope 2 accounting "
        "adopts standard location-based grid emission calculation principles."
    )
    compliance_box = Table([[Paragraph(compliance_text, callout_text)]], colWidths=[523])
    compliance_box.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f1f5f9')),
        ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
        ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(compliance_box)

    # Build the document using NumberedCanvas
    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
