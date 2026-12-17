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


def bank_table(rows, cover=None, grid=True):
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(850, 400), invariant=1)
    if cover:
        canvas.drawString(20, 360, "Account Summary")
        canvas.drawString(20, 335, cover)
        canvas.showPage()
    canvas.drawString(20, 375, "Statement Period     October 2025")
    canvas.drawString(20, 350, "Opening Balance     100.00")
    canvas.drawRightString(820, 350, "CUSTOMER STATEMENT")
    widths = (
        [70, 70, 85, 85, 85, 85, 105, 215]
        if len(rows[0]) == 8
        else [130] * len(rows[0])
    )
    table = Table(rows, colWidths=widths, rowHeights=40)
    table.setStyle(
        TableStyle(
            [
                *([("GRID", (0, 0), (-1, -1), 0.6, colors.lightgrey)] if grid else []),
                ("BACKGROUND", (0, 0), (-1, 0), colors.black),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    table.wrapOn(canvas, 810, 300)
    table.drawOn(canvas, 20, 310 - 40 * len(rows))
    canvas.showPage()
    canvas.save()
    return stream.getvalue()


@pytest.mark.parametrize("grid", [True, False])
def test_summary_above_transaction_grid(grid):
    data = bank_table(
        [
            [
                "Trans. Date",
                "Value Date",
                "Reference",
                "Debits",
                "Credits",
                "Balance",
                "Originating Branch",
                "Remarks",
            ],
            [
                "01-Oct-2025",
                "02-Oct-2025",
                "R1",
                "",
                "2,500.00",
                "2,600.00",
                "DEMO",
                "TRANSFER BETWEEN CUSTOMERS\nDEMO REFUND",
            ],
            [
                "02-Oct-2025",
                "03-Oct-2025",
                "R2",
                "200.00",
                "",
                "2,400.00",
                "DEMO",
                "WEB DEMO STORE",
            ],
            [
                "02-Oct-2025",
                "03-Oct-2025",
                "R3",
                ".75",
                "",
                "2,399.25",
                "DEMO",
                "VAT CHARGES",
            ],
        ],
        grid=grid,
    )
    rows = parse_pdf(data)
    assert rows[0].date.day == 1
    assert rows[0].description == "TRANSFER BETWEEN CUSTOMERS DEMO REFUND"
    assert [(r.direction, r.amount_kobo, r.balance_kobo) for r in rows] == [
        ("credit", 250000, 260000),
        ("debit", 20000, 240000),
        ("debit", 75, 239925),
    ]


@pytest.mark.parametrize(
    ("head", "values"),
    [
        (
            [
                "Posting Date",
                "Transaction Description",
                "Money Out",
                "Money In",
                "Ledger Balance",
            ],
            ["01/10/2025", "BUS FARE", "15.00", "", "85.00"],
        ),
        (
            ["Value Date", "Particulars", "DR (NGN)", "CR (NGN)", "Balance [NGN]"],
            ["01/10/2025", "BUS FARE", "15.00", "", "85.00"],
        ),
        (
            [
                "Txn Date",
                "Transaction\nNarration",
                "Transaction Amount",
                "Running Balance",
            ],
            ["01/10/2025", "BUS FARE", "-15.00", "85.00"],
        ),
    ],
)
def test_other_layouts_after_summary(head, values):
    (row,) = parse_pdf(bank_table([head, values], cover="Currency: NGN"))
    assert (row.description, row.direction, row.amount_kobo, row.balance_kobo) == (
        "BUS FARE",
        "debit",
        1500,
        8500,
    )


def test_never_skip_unrecognised_transaction_page():
    data = bank_table(
        [["Date", "Details", "Amount"], ["01/10/2025", "BUS FARE", "-15.00"]],
        cover="01/10/2025    SHOP    123.00",
    )
    with pytest.raises(ValueError, match="page 1"):
        parse_pdf(data)


if __name__ == "__main__":
    FIXTURE.write_bytes(encrypted())
