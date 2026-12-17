"""Build private statement exports entirely in memory."""

from collections import Counter
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from xlsxwriter import Workbook

from app.models.transactions import StoredTransaction
from app.services.flags import find_flags


def amount(value: int) -> str:
    naira, kobo = divmod(abs(value), 100)
    return f"{'-' if value < 0 else ''}{naira:,}.{kobo:02}"


def report(rows: list[StoredTransaction], kind: str) -> bytes:
    output = BytesIO()
    months: dict[str, Counter] = {}
    categories = Counter()
    flags = find_flags(rows)
    for row in rows:
        month = row.date.strftime("%Y-%m")
        months.setdefault(month, Counter())[row.direction] += row.amount_kobo
        if row.direction == "debit":
            categories[row.category] += row.amount_kobo
    summary = [
        [m, amount(v["credit"]), amount(v["debit"]), amount(v["credit"] - v["debit"])]
        for m, v in sorted(months.items())
    ]
    if kind == "xlsx":
        with Workbook(
            output,
            {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
        ) as book:
            header = book.add_format(
                {"bold": True, "bg_color": "#294DF3", "font_color": "white"}
            )

            def sheet(name, columns, widths, records):
                tab = book.add_worksheet(name)
                tab.freeze_panes(1, 0)
                tab.write_row(0, 0, columns, header)
                for i, width in enumerate(widths):
                    tab.set_column(i, i, width)
                for index, record in enumerate(records, 1):
                    tab.write_row(index, 0, record)
                tab.autofilter(0, 0, len(records), len(columns) - 1)

            sheet(
                "Transactions",
                [
                    "ID",
                    "Date",
                    "Description",
                    "Category",
                    "Direction",
                    "Amount NGN",
                    "Balance NGN",
                    "Kobo (exact)",
                ],
                [9, 23, 65, 18, 14, 22, 22, 25],
                [
                    [
                        r.id,
                        r.date.isoformat(" "),
                        r.description,
                        r.category,
                        r.direction,
                        amount(r.amount_kobo),
                        amount(r.balance_kobo) if r.balance_kobo is not None else "",
                        str(r.amount_kobo),
                    ]
                    for r in rows
                ],
            )
            sheet(
                "Monthly",
                ["Month", "In NGN", "Out NGN", "Net NGN"],
                [16, 24, 24, 24],
                summary,
            )
            sheet(
                "Flags",
                ["ID", "Review flag", "Reason"],
                [10, 26, 95],
                [[f.transaction_id, f.kind, f.reason] for f in flags],
            )
        return output.getvalue()

    pdf = Canvas(output, pagesize=A4)
    pdf.setTitle("Naira Ledger | Statement summary")

    def page():
        pdf.setFillColor("#294DF3")
        pdf.rect(0, 750, 596, 94, fill=1, stroke=0)
        pdf.setFillColor("white")
        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawString(40, 798, "Naira Ledger   /   Statement summary")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(
            40,
            772,
            f"{len(rows)} transactions    |    NGN    |    {len(flags)} review flags",
        )
        pdf.setFillColor("#152850")
        pdf.drawString(
            40,
            26,
            f"Private    /    Page {pdf.getPageNumber()}    /    Flags are suggestions for review.",
        )
        return 718

    y = page()

    def line(text, heading=False):
        nonlocal y
        if y < 60:
            pdf.showPage()
            y = page()
        pdf.setFont("Helvetica-Bold" if heading else "Helvetica", 12 if heading else 10)
        pdf.setFillColor("#294DF3" if heading else "#152850")
        pdf.drawString(40, y, text.replace("₦", "NGN "))
        y -= 24 if heading else 18

    line("Monthly cash flow", True)
    for month, inflow, outflow, net in summary:
        line(f"{month}     In {inflow}     Out {outflow}     Net {net}")
    line("Spending by category", True)
    for category, total in categories.most_common():
        line(f"{category.replace('_', ' ').title()}    {amount(total)}")
    line("Transactions to review", True)
    if not flags:
        line("No flags found.")
    for flag in flags:
        line(f"#{flag.transaction_id}   {flag.reason}")
    pdf.save()
    return output.getvalue()
