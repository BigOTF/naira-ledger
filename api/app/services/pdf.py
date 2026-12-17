"""Read text tables in memory and share transaction validation with CSV imports."""

import re
from io import BytesIO

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException

from app.constants.limits import MAX_PDF_PAGES
from app.models.transactions import Transaction
from app.services.ingest import build_transaction, map_header


class PasswordRequired(Exception):
    """The document needs an opening password."""


class InvalidStatement(ValueError):
    """A safe, user-facing extraction error."""


_ALIASES = {
    "txn date": "date",
    "trans date": "date",
    "transaction details": "description",
    "particulars": "description",
    "debit amount": "debit",
    "credit amount": "credit",
    "withdrawals": "debit",
    "deposits": "credit",
    "dr": "debit",
    "cr": "credit",
}
_UNREADABLE = "Could not read the PDF. Use a text-based bank statement or export a CSV."


def _header(row: list[str]) -> dict[str, int] | None:
    names = []
    for cell in row:
        name = re.sub(r"[\s(]*(?:ngn|₦)\)?$", "", cell.lower()).strip()
        names.append(_ALIASES.get(name, name))
    try:
        return map_header(names)
    except ValueError:
        raise InvalidStatement("Ambiguous PDF columns. Export a CSV instead.") from None


def _aligned_table(page: Page) -> list[list[str]]:
    """Recover columns in unruled statements using the header's horizontal positions."""
    lines: list[list[dict]] = []
    for word in page.extract_words():
        if not lines or abs(word["top"] - lines[-1][0]["top"]) > 3:
            lines.append([])
        lines[-1].append(word)
    starts = []
    numeric_ends = {}
    rows = []
    for words in lines:
        cells = []
        positions = []
        right_edges = []
        for i, word in enumerate(words):
            if not i or word["x0"] - words[i - 1]["x1"] > 8:
                cells.append(word["text"])
                positions.append(word["x0"])
                right_edges.append(word["x1"])
            else:
                cells[-1] += " " + word["text"]
                right_edges[-1] = word["x1"]
        header = _header(cells)
        if header:
            starts = positions
            numeric_ends = {
                i: right_edges[i]
                for key, i in header.items()
                if key in {"debit", "credit", "amount", "balance"}
            }
            rows.append(cells)
            continue
        if not starts or re.fullmatch(
            r"Page \d+(?: of \d+)?", " ".join(cells), re.IGNORECASE
        ):
            continue
        row = [""] * len(starts)
        for word in words:
            # A long right-aligned credit can begin left of its header.
            index = max(
                (i for i, x in enumerate(starts) if word["x0"] >= x - 4), default=0
            )
            if re.fullmatch(r"[+₦\d.,-]+", word["text"]):
                for i, end in numeric_ends.items():
                    if abs(word["x1"] - end) <= 3:
                        index = i
                        break
            row[index] = (row[index] + " " + word["text"]).strip()
        rows.append(row)
    return rows


def _page_rows(page: Page) -> list[list[str]]:
    if not page.chars:
        raise InvalidStatement(
            f"Page {page.page_number} has no selectable text. Scans require OCR or a CSV export."
        )
    tables = []
    for table in page.extract_tables():
        rows = [[" ".join((cell or "").split()) for cell in row] for row in table]
        if any(_header(row) for row in rows):
            tables.extend(rows)
    return tables or _aligned_table(page)


def _extract(document: pdfplumber.PDF) -> list[Transaction]:
    if len(document.pages) > MAX_PDF_PAGES:
        raise InvalidStatement(f"PDF exceeds {MAX_PDF_PAGES} pages.")
    result = []
    line = 0
    for page in document.pages:
        columns = None
        before = len(result)
        pending = []
        for row in _page_rows(page):
            line += 1
            header = _header(row)
            if header:
                columns = header
                width = len(row)
                continue
            if not columns or not any(row):
                continue
            if len(row) != width:
                raise InvalidStatement(
                    f"Unexpected table width on page {page.page_number}."
                )
            fields = {key: row[index] for key, index in columns.items()}
            if [k for k, v in fields.items() if v] == ["description"] and pending:
                pending[-1][1]["description"] += " " + fields["description"]
                continue
            pending.append((line, fields))
        for number, fields in pending:
            try:
                result.append(build_transaction(number, fields))
            except ValueError:
                raise InvalidStatement(
                    f"Invalid transaction on page {page.page_number}, table row {number}. Check the layout or export CSV."
                ) from None
        if len(result) == before:
            raise InvalidStatement(
                f"No supported transaction table on page {page.page_number}. Export CSV or use a PDF with column headings on each page."
            )
        page.close()
    if not result:
        raise InvalidStatement(_UNREADABLE)
    return result


def parse_pdf(data: bytes, password: str = "") -> list[Transaction]:
    if not data.startswith(b"%PDF-"):
        raise InvalidStatement(_UNREADABLE)
    try:
        with pdfplumber.open(BytesIO(data), password=password) as document:
            return _extract(document)
    except InvalidStatement:
        raise
    except PdfminerException as exc:
        if exc.args and isinstance(exc.args[0], PDFPasswordIncorrect):
            raise PasswordRequired from None
        raise InvalidStatement(_UNREADABLE) from None
    except Exception:  # noqa: BLE001 - keep parser internals and document data out of responses
        raise InvalidStatement(_UNREADABLE) from None
