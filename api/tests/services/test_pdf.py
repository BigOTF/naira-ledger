from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfWriter
from reportlab.lib import colors
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Table, TableStyle

from app.services.pdf import PasswordRequired, parse_pdf

FIXTURE = Path(__file__).parents[1] / "fixtures" / "locked.pdf"


def statement(grid=True, pages=1, malformed=False, blank=False, right=False):
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(600, 340), invariant=1)
    for page in range(pages):
        if not blank:
            canvas.setFont("Helvetica-Bold", 16)
            canvas.drawString(35, 295, "DEMO BANK   /   Synthetic statement")
            rows = [
                ["Transaction Date", "Narration", "Debit (NGN)", "Credit", "Balance"],
                ["01/10/2025", "NIP SALARY", "", "5,000.00", "5,000.00"],
                [
                    "02/10/2025",
                    "BUS FARE",
                    "bad" if malformed else "250.75",
                    "",
                    "4,749.25",
                ],
            ]
            if page:
                rows = [
                    ["Date", "Description", "Amount", "Balance"],
                    ["03-Oct-2025", "SMS ALERT FEE", "-10.25", "4,739.00"],
                ]
            if grid:
                table = Table(
                    rows,
                    colWidths=[110, 140, 85, 90, 100][: len(rows[0])],
                    rowHeights=28,
                )
                table.setStyle(
                    TableStyle(
                        [
                            ("GRID", (0, 0), (-1, -1), 1, colors.grey),
                            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                        ]
                    )
                )
                table.wrapOn(canvas, 530, 300)
                table.drawOn(canvas, 35, 165)
            else:
                canvas.setFont("Helvetica", 10)
                for i, row in enumerate(rows):
                    for j, cell in enumerate(row):
                        if right and j >= 2:
                            canvas.drawRightString(
                                [390, 470, 550][j - 2], 250 - 22 * i, cell
                            )
                            continue
                        canvas.drawString(
                            [35, 160, 315, 405, 490][j], 250 - 22 * i, cell
                        )
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def encrypted():
    writer = PdfWriter(clone_from=BytesIO(statement(pages=2)))
    writer.encrypt("demo-only", algorithm="AES-256")
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


@pytest.mark.parametrize("grid", [True, False])
def test_pdf_tables(grid):
    rows = parse_pdf(statement(grid=grid, pages=2))
    assert [(row.direction, row.amount_kobo, row.balance_kobo) for row in rows] == [
        ("credit", 500000, 500000),
        ("debit", 25075, 474925),
        ("debit", 1025, 473900),
    ]
    assert rows[1].description == "BUS FARE"
    assert len({row.source_line for row in rows}) == 3


def test_right_aligned_credit():
    assert parse_pdf(statement(grid=False, right=True)) == parse_pdf(
        statement(grid=False)
    )


def test_encryption():
    data = FIXTURE.read_bytes()
    for password in ("", "wrong"):
        with pytest.raises(PasswordRequired):
            parse_pdf(data, password)
    assert parse_pdf(data, "demo-only") == parse_pdf(statement(pages=2))


def test_unreadable():
    for data in [
        b"not a PDF",
        b"%PDF-1.4 invalid",
        statement(blank=True),
        statement(malformed=True),
    ]:
        with pytest.raises(ValueError):
            parse_pdf(data)


if __name__ == "__main__":
    FIXTURE.write_bytes(encrypted())
