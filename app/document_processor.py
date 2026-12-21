import csv
import re
from pathlib import Path

import pdfplumber


SUPPORTED_DOCUMENT_EXTENSIONS = {".pdf", ".md", ".csv"}


def extract_pdf_text(pdf_path: str | Path) -> str:
    """Extract text from all pages of a PDF."""
    extracted_pages = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            extracted_pages.append(page_text)

    return "\n\n".join(extracted_pages)


def extract_csv_text(csv_path: str | Path) -> str:
    """Extract readable text rows from a CSV file for masking and indexing."""
    path = Path(csv_path)
    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        rows = list(csv.reader(csv_file))

    if not rows:
        return ""

    headers = [header.strip() for header in rows[0]]
    formatted_rows = []

    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        if headers and len(headers) == len(row):
            pairs = [
                f"{header}: {value.strip()}"
                for header, value in zip(headers, row)
                if header and value.strip()
            ]
            if pairs:
                formatted_rows.append(" | ".join(pairs))
                continue
        formatted_rows.append(", ".join(cell.strip() for cell in row if cell.strip()))

    if not formatted_rows:
        return ", ".join(header for header in headers if header)

    return "\n".join(formatted_rows)


def extract_document_text(file_path: str | Path) -> str:
    """Extract text consistently from PDF, Markdown, or CSV files."""
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return extract_pdf_text(path)
    if suffix == ".md":
        return path.read_text(encoding="utf-8-sig")
    if suffix == ".csv":
        return extract_csv_text(path)

    raise ValueError(f"Unsupported document format: {suffix}")

def extract_pdf_pages(pdf_path):
    pages = []

    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""

            pages.append({
                "page_number": page_number,
                "text": text
            })

    return pages


def extract_rule_section(pages, rule_number):
    full_text = "\n".join(page["text"] for page in pages)

    pattern = rf"(?m)^{rule_number}\.\s+.+?(?=^\d+\.\s+[A-Z]|\Z)"

    match = re.search(pattern, full_text, flags=re.DOTALL | re.MULTILINE)

    return match.group(0).strip() if match else None


def extract_rule_clauses(rule_text, rule_number):
    letter_pattern = r"(?m)^\(([a-z])\)\s+"
    number_pattern = r"(?m)^\((\d+)\)\s+"

    letter_matches = list(re.finditer(letter_pattern, rule_text))
    number_matches = list(re.finditer(number_pattern, rule_text))

    clauses = []

    if letter_matches:
        matches = letter_matches
        clause_type = "letter"
    else:
        matches = number_matches
        clause_type = "number"

    for index, match in enumerate(matches):
        start = match.end()

        if index + 1 < len(matches):
            end = matches[index + 1].start()
        else:
            end_match = re.search(number_pattern, rule_text[start:])
            end = start + end_match.start() if end_match else len(rule_text)

        legal_reference = (
            f"Rule {rule_number}(1)({match.group(1)})"
            if clause_type == "letter"
            else f"Rule {rule_number}({match.group(1)})"
        )

        clauses.append({
            "legal_reference": legal_reference,
            "requirement_text": " ".join(rule_text[start:end].split())
        })

    return clauses


def find_rule_start_page(pages, rule_number):
    import re

    pattern = rf"(?m)^{rule_number}\.\s+"

    for page in pages:
        if re.search(pattern, page["text"]):
            return page["page_number"]

    return None



def extract_requirements_with_sources(pdf_path, rule_number, source_document_id=None, source_document_name=None):
    pages = extract_pdf_pages(pdf_path)

    rule_text = extract_rule_section(pages, rule_number)

    if not rule_text:
        return []

    clauses = extract_rule_clauses(rule_text, rule_number)
    start_page = find_rule_start_page(pages, rule_number)
    parent_obligation = extract_rule_preamble(rule_text)

    for clause in clauses:
        clause["source_document"] = (
            source_document_name or Path(pdf_path).name
        )
        clause["source_page"] = start_page
        clause["parent_obligation"] = parent_obligation
        clause["source_document_id"] = source_document_id

    return clauses

def extract_markdown_requirements(markdown_path, source_document_id=None, source_document_name=None):
    """Extract atomic ### requirement headings from structured Markdown regulations."""
    path = Path(markdown_path)
    text = path.read_text(encoding="utf-8-sig")

    requirements = []
    matches = list(re.finditer(
        r"^###\s+([A-Z][A-Z0-9:-]+)\s*[—-]\s*([^\n]+)\n(.+?)(?=^###\s+|^\*\*Dataset notice:|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    ))

    for match in matches:
        requirement_code, title, body = match.groups()
        requirement_text = " ".join(
            line.strip()
            for line in body.splitlines()
            if line.strip() and not line.startswith("**")
        ).strip()

        if len(requirement_text) < 10:
            continue

        requirements.append({
            "legal_reference": title.strip(),
            "requirement_text": requirement_text,
            "source_document": source_document_name or path.name,
            "source_page": 1,
            "parent_obligation": title.strip(),
            "source_document_id": source_document_id,
            "requirement_code_hint": requirement_code,
        })

    return requirements


def extract_rule_preamble(rule_text):
    match = re.search(r"(?m)^\((?:[a-z]|\d+)\)\s+", rule_text)

    if not match:
        return "No separate introductory obligation identified."

    preamble = " ".join(rule_text[:match.start()].split())

    return preamble if len(preamble) >= 10 else (
        "No separate introductory obligation identified."
    )
