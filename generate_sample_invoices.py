"""
generate_sample_invoices.py
THIS IS JUST FOR TESTING (FAKE DATA)
----------------------------
Generates a set of realistic sample invoice PDFs (including some with
intentional issues like missing fields or duplicate numbers) for testing
and for inclusion in the submission package.
"""

import sys
from pathlib import Path
from datetime import date, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

OUT_DIR = Path(__file__).resolve().parent / "sample_invoices"
OUT_DIR.mkdir(exist_ok=True)

styles = getSampleStyleSheet()


def make_invoice(
    filename,
    invoice_number,
    vendor,
    customer,
    invoice_date,
    due_date,
    items,
    currency="USD",
    tax_rate=0.10,
    omit_total=False,
):
    path = OUT_DIR / filename
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    elements = [
        Paragraph(f"<b>{vendor}</b>", styles["Title"]),
        Spacer(1, 10),
        Paragraph(f"Invoice Number: {invoice_number}", styles["Normal"]),
        Paragraph(f"Vendor: {vendor}", styles["Normal"]),
        Paragraph(f"Customer: {customer}", styles["Normal"]),
        Paragraph(f"Invoice Date: {invoice_date}", styles["Normal"]),
        Paragraph(f"Due Date: {due_date}", styles["Normal"]),
        Spacer(1, 16),
    ]

    subtotal = sum(qty * price for _, qty, price in items)
    tax = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax, 2)

    table_data = [["Description", "Qty", "Unit Price", "Line Total"]]
    for desc, qty, price in items:
        table_data.append([desc, str(qty), f"{price:.2f}", f"{qty * price:.2f}"])
    table = Table(table_data, colWidths=[220, 50, 90, 90])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 14))
    elements.append(Paragraph(f"Tax Amount: ${tax:.2f}", styles["Normal"]))
    if not omit_total:
        elements.append(Paragraph(f"Total Amount: ${total:.2f}", styles["Normal"]))
    elements.append(Paragraph(f"Currency: {currency}", styles["Normal"]))
    elements.append(Paragraph("Payment Status: Pending", styles["Normal"]))

    doc.build(elements)
    print(f"Created {path}")


if __name__ == "__main__":
    today = date.today()

    make_invoice(
        "invoice_001_acme.pdf", "INV-1001", "Acme Cloud Hosting Co", "Umar Khan Pvt Ltd",
        today.isoformat(), (today + timedelta(days=15)).isoformat(),
        [("AWS Server Hosting - Monthly", 1, 250.00), ("API Gateway Usage", 1, 75.00)],
    )

    make_invoice(
        "invoice_002_office.pdf", "INV-1002", "BrightWay Office Supplies", "Umar Khan Pvt Ltd",
        (today - timedelta(days=5)).isoformat(), (today + timedelta(days=10)).isoformat(),
        [("A4 Paper Reams", 20, 4.50), ("Printer Ink Cartridges", 5, 18.00)],
    )

    make_invoice(
        "invoice_003_travel.pdf", "INV-1003", "SkyLine Travel & Logistics", "Umar Khan Pvt Ltd",
        (today - timedelta(days=20)).isoformat(), (today - timedelta(days=5)).isoformat(),
        [("Flight Booking - Business Trip", 1, 420.00), ("Hotel - 3 nights", 3, 90.00)],
    )

    make_invoice(
        "invoice_004_consulting.pdf", "INV-1004", "Sterling Legal & Consulting", "Umar Khan Pvt Ltd",
        (today - timedelta(days=2)).isoformat(), (today + timedelta(days=28)).isoformat(),
        [("Contract Review Services", 4, 100.00)],
    )

    # Duplicate of INV-1001 (same vendor + number) to test duplicate detection
    make_invoice(
        "invoice_005_duplicate.pdf", "INV-1001", "Acme Cloud Hosting Co", "Umar Khan Pvt Ltd",
        today.isoformat(), (today + timedelta(days=15)).isoformat(),
        [("AWS Server Hosting - Monthly", 1, 250.00), ("API Gateway Usage", 1, 75.00)],
    )

    # Invoice with missing total amount, to test validation
    make_invoice(
        "invoice_006_incomplete.pdf", "INV-1006", "Marketing Pulse Agency", "Umar Khan Pvt Ltd",
        today.isoformat(), (today + timedelta(days=15)).isoformat(),
        [("Social Media Campaign - June", 1, 600.00)],
        omit_total=True,
    )

    make_invoice(
        "invoice_007_utilities.pdf", "INV-1007", "CityGrid Utilities", "Umar Khan Pvt Ltd",
        (today - timedelta(days=40)).isoformat(), (today - timedelta(days=25)).isoformat(),
        [("Electricity Bill - May", 1, 180.00), ("Internet Service", 1, 60.00)],
    )
