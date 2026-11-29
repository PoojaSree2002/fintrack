import io
from datetime import datetime
from typing import List
from collections import defaultdict

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT

from app.models import User, Transaction


def format_safe_currency(amount: float, symbol: str) -> str:
    """
    Format currency amount safely for ReportLab default Helvetica font.
    Standard Helvetica handles $, but may struggle with Rupee character glyphs.
    """
    sym = symbol
    if sym == "₹":
        sym = "INR "
    elif sym not in ["$", "€", "£", "¥"]:
        sym = f"{symbol} "
    return f"{sym}{amount:,.2f}"


def generate_pdf_statement(user: User, month_str: str, transactions: List[Transaction]) -> io.BytesIO:
    """
    Generates a beautifully designed, multi-page financial statement PDF report.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom typography
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#0f172a')
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#64748b')
    )

    section_heading = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=16,
        textColor=colors.HexColor('#1e293b'),
        spaceBefore=14,
        spaceAfter=8
    )

    cell_bold = ParagraphStyle(
        'CellBold',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor('#0f172a')
    )

    cell_regular = ParagraphStyle(
        'CellRegular',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10,
        textColor=colors.HexColor('#334155')
    )

    cell_right = ParagraphStyle(
        'CellRight',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10,
        alignment=TA_RIGHT,
        textColor=colors.HexColor('#0f172a')
    )

    cell_success = ParagraphStyle(
        'CellSuccess',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        alignment=TA_RIGHT,
        textColor=colors.HexColor('#059669')
    )

    cell_danger = ParagraphStyle(
        'CellDanger',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11,
        alignment=TA_RIGHT,
        textColor=colors.HexColor('#dc2626')
    )

    story = []

    # Parse Month Label
    try:
        month_dt = datetime.strptime(month_str, "%Y-%m")
        month_label = month_dt.strftime("%B %Y")
    except Exception:
        month_label = month_str

    currency = user.currency or "$"

    # Calculate Totals
    total_income = sum(t.amount for t in transactions if t.type == "income")
    total_expense = sum(t.amount for t in transactions if t.type == "expense")
    net_savings = total_income - total_expense
    savings_rate = round((net_savings / total_income * 100), 1) if total_income > 0 else 0

    # 1. Header Banner
    header_data = [
        [
            Paragraph("<b>FinTrack</b> · Financial Statement", title_style),
            Paragraph(f"<b>Period:</b> {month_label}<br/><b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}", cell_right)
        ],
        [
            Paragraph(f"Account Holder: <b>{user.full_name}</b> ({user.email})", subtitle_style),
            Paragraph("Status: Verified Official", cell_right)
        ]
    ]
    header_table = Table(header_data, colWidths=[340, 200])
    header_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#6366f1"), spaceBefore=4, spaceAfter=14))

    # 2. Executive KPI Summary Cards
    kpi_data = [
        [
            Paragraph("<b>TOTAL INCOME</b>", cell_regular),
            Paragraph("<b>TOTAL EXPENSES</b>", cell_regular),
            Paragraph("<b>NET SAVINGS</b>", cell_regular),
            Paragraph("<b>SAVINGS RATE</b>", cell_regular)
        ],
        [
            Paragraph(f"<b>{format_safe_currency(total_income, currency)}</b>", cell_success),
            Paragraph(f"<b>{format_safe_currency(total_expense, currency)}</b>", cell_danger),
            Paragraph(f"<b>{format_safe_currency(net_savings, currency)}</b>", cell_bold),
            Paragraph(f"<b>{savings_rate}%</b>", cell_bold)
        ]
    ]
    kpi_table = Table(kpi_data, colWidths=[135, 135, 135, 135])
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0')),
        ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 16))

    # 3. Category Breakdown Section
    category_totals = defaultdict(lambda: {"count": 0, "total": 0.0, "type": "expense"})
    for t in transactions:
        cat_name = t.category.name if t.category else "Uncategorized"
        category_totals[cat_name]["count"] += 1
        category_totals[cat_name]["total"] += t.amount
        category_totals[cat_name]["type"] = t.type

    story.append(Paragraph("<b>Category Spending & Income Breakdown</b>", section_heading))

    cat_table_data = [
        [
            Paragraph("<b>Category</b>", cell_bold),
            Paragraph("<b>Type</b>", cell_bold),
            Paragraph("<b>Transactions</b>", cell_bold),
            Paragraph("<b>Total Amount</b>", cell_bold),
            Paragraph("<b>% Share</b>", cell_bold)
        ]
    ]

    for cat_name, stats in sorted(category_totals.items(), key=lambda x: x[1]["total"], reverse=True):
        is_expense = stats["type"] == "expense"
        base_amt = total_expense if is_expense else total_income
        share = round((stats["total"] / base_amt * 100), 1) if base_amt > 0 else 0
        cat_table_data.append([
            Paragraph(cat_name, cell_regular),
            Paragraph(stats["type"].capitalize(), cell_regular),
            Paragraph(str(stats["count"]), cell_regular),
            Paragraph(format_safe_currency(stats["total"], currency), cell_danger if is_expense else cell_success),
            Paragraph(f"{share}%", cell_right)
        ])

    cat_table = Table(cat_table_data, colWidths=[160, 80, 90, 110, 100])
    cat_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('TOPPADDING', (0, 0), (-1, 0), 6),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#fbfcfd')]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 1), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 5),
    ]))
    story.append(cat_table)
    story.append(Spacer(1, 16))

    # 4. Itemized Transactions Ledger
    story.append(Paragraph("<b>Itemized Transactions Ledger</b>", section_heading))

    tx_table_data = [
        [
            Paragraph("<b>Date</b>", cell_bold),
            Paragraph("<b>Description</b>", cell_bold),
            Paragraph("<b>Category</b>", cell_bold),
            Paragraph("<b>Method</b>", cell_bold),
            Paragraph("<b>Type</b>", cell_bold),
            Paragraph("<b>Amount</b>", cell_bold)
        ]
    ]

    sorted_txs = sorted(transactions, key=lambda x: (x.date, x.id), reverse=True)

    if sorted_txs:
        for t in sorted_txs:
            is_inc = t.type == "income"
            amt_formatted = ("+ " if is_inc else "- ") + format_safe_currency(t.amount, currency)
            amt_style = cell_success if is_inc else cell_danger

            tx_table_data.append([
                Paragraph(t.date, cell_regular),
                Paragraph(t.description or "—", cell_regular),
                Paragraph(t.category.name if t.category else "General", cell_regular),
                Paragraph(t.payment_method or "Card", cell_regular),
                Paragraph(t.type.capitalize(), cell_regular),
                Paragraph(amt_formatted, amt_style)
            ])
    else:
        tx_table_data.append([
            Paragraph("No transactions recorded for this period.", cell_regular),
            Paragraph("", cell_regular),
            Paragraph("", cell_regular),
            Paragraph("", cell_regular),
            Paragraph("", cell_regular),
            Paragraph("0.00", cell_regular)
        ])

    tx_table = Table(tx_table_data, colWidths=[65, 175, 110, 75, 55, 60])
    tx_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('TOPPADDING', (0, 0), (-1, 0), 6),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f8fafc')]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 1), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 1), (-1, -1), 4),
    ]))
    story.append(tx_table)

    # Footer note
    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1"), spaceBefore=4, spaceAfter=8))
    story.append(Paragraph("This statement was automatically produced by FinTrack Personal Finance Tracker. Keep this document for your personal records and tax accounting.", subtitle_style))

    doc.build(story)
    buffer.seek(0)
    return buffer

