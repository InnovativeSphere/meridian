"""
generate_pdf.py — Per‑household vulnerability assessment report for Meridian.
Creates a clean, human‑readable PDF with tables, summary, and a chart.
"""

import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fpdf import FPDF
from fpdf.enums import XPos, YPos
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import os
from config import settings


def generate_report(assessment: dict, output_dir: str | None = None) -> str:
    """
    Generate a PDF vulnerability report for a single household.

    Args:
        assessment: Dictionary with all household scoring data.
        output_dir: Where to save the PDF (default: config.report_output_dir).

    Returns:
        Path to the saved PDF file.
    """
    output_dir = Path(output_dir or settings.report_output_dir)
    output_dir.mkdir(exist_ok=True)

    household_id = assessment.get('household_id', 'UNKNOWN')
    filename = f"risk_assessment_{household_id}.pdf"
    pdf_path = output_dir / filename

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # ---- Header ----
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 12, "Vulnerability Assessment Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 8, f"Household ID: {household_id}  |  State: {assessment.get('state', 'N/A')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')
    pdf.cell(0, 8, f"Assessment Date: {assessment.get('assessment_date', 'N/A')}", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')
    pdf.ln(6)

    # ---- Score Summary Table ----
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Score Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)

    table_data = [
        ("Score A - Poverty/Consumption", ""),
        ("  Poverty Ratio", f"{assessment.get('poverty_ratio', 'N/A'):.2f}"),
        ("  Score A Tier", assessment.get('score_a_tier', 'N/A')),
        ("Score B - Risk/Shock Exposure", ""),
        ("  Shock Count", str(assessment.get('shock_count', 'N/A'))),
        ("  Food Insecurity", "Yes" if assessment.get('food_insecure') else "No"),
        ("  Price Trend Risk", f"{assessment.get('price_trend_risk', 0.0):.1f}%"),
        ("  Score B Tier", assessment.get('score_b_tier', 'N/A')),
        ("", ""),
        ("Final Vulnerability Tier", assessment.get('vulnerability_tier', 'N/A')),
    ]

    for label, value in table_data:
        pdf.set_font("Helvetica", "B" if "Score" in label or "Final" in label else "", 10)
        pdf.cell(80, 7, label, border=0)
        pdf.cell(80, 7, value, border=0, new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(6)

    # ---- Written Summary ----
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Assessment Summary", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)

    tier = assessment.get('vulnerability_tier', 'Unknown')
    score_a = assessment.get('score_a_tier', 'Unknown')
    score_b = assessment.get('score_b_tier', 'Unknown')

    summaries = {
        "High": "This household is at high risk. Both consumption levels and exposure to shocks indicate significant economic vulnerability. Immediate support or intervention may be warranted.",
        "Medium": "This household is moderately vulnerable. While some indicators are stable, there are warning signs -- such as recent shocks or food insecurity -- that suggest potential decline if conditions worsen.",
        "Low": "This household appears stable. Both consumption and risk exposure are within manageable levels. Continued monitoring is recommended, but no immediate intervention is required."
    }

    summary = summaries.get(tier, "Insufficient data to provide a complete assessment.")
    detail = f"The household's poverty status is rated **{score_a}**, and its risk/shock exposure is rated **{score_b}**."
    pdf.multi_cell(0, 7, f"{summary}\n\n{detail}")
    pdf.ln(4)

    # ---- Chart: Score Breakdown ----
    chart_path = output_dir / f"chart_{household_id}.png"
    fig, ax = plt.subplots(figsize=(5, 3))
    labels = ['Score A\n(Poverty)', 'Score B\n(Risk)']
    tiers = [score_a, score_b]
    colors = ['#2E86C1', '#E74C3C']
    y_vals = [3 if t == 'Low' else 2 if t == 'Medium' else 1 for t in tiers]
    ax.bar(labels, y_vals, color=colors)
    ax.set_ylim(0, 4)
    ax.set_ylabel('Vulnerability Level')
    ax.set_title('Score Breakdown')
    plt.tight_layout()
    plt.savefig(chart_path, dpi=120)
    plt.close()

    pdf.image(str(chart_path), x=40, w=130)
    pdf.ln(4)

    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(0, 6, "Meridian - Economic Resilience Forecaster | Generated automatically", new_x=XPos.LMARGIN, new_y=YPos.NEXT, align='C')

    pdf.output(str(pdf_path))
    os.remove(chart_path)  # clean up temporary chart

    print(f"Report saved to {pdf_path}")
    return str(pdf_path)


# ----------------------------------------------------------------------
# QUICK SELF‑TEST
# ----------------------------------------------------------------------
if __name__ == "__main__":
    sample = {
        "household_id": "HH-0001",
        "state": "Borno",
        "assessment_date": "2026-06-24",
        "poverty_ratio": 1.23,
        "score_a_tier": "Medium",
        "shock_count": 2,
        "food_insecure": True,
        "price_trend_risk": 12.5,
        "score_b_tier": "High",
        "vulnerability_tier": "High"
    }
    path = generate_report(sample)
    print(f"Sample report: {path}")