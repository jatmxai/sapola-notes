from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "decipher_anatomy_cleaned_merged.txt"
OUT_HTML = ROOT / "pdfs" / "decipher-anatomy-cleaned-tabular.html"

QUESTION_TYPES = {
    "LONG ESSAYS",
    "SHORT ESSAYS",
    "SHORT ANSWERS",
    "DRAW AND LABEL",
    "MCQS",
    "MCQs",
}
IGNORE_LINES = {
    "DECIPHER | ANATOMY-1",
    "DECIPHER",
    "ANATOMY-1",
    "ANATOMY-II",
    "ANATOMY PAPER-I",
    "ANATOMY PAPER-II",
    "TOPICS | QUESTIONS | YEAR",
}


@dataclass
class Row:
    topic: str
    qtype: str
    number: str
    question: str
    year: str


def normalize_heading(text: str) -> str:
    return text.strip().replace("MCQs", "MCQS")


def looks_like_topic(text: str) -> bool:
    if "|" in text:
        return False
    if text in QUESTION_TYPES or text in IGNORE_LINES:
        return False
    if re.fullmatch(r"-?\d+-?", text):
        return False
    letters = [ch for ch in text if ch.isalpha()]
    return bool(letters) and text.upper() == text


def parse() -> list[Row]:
    rows: list[Row] = []
    topic = ""
    qtype = ""
    pending_topic_prefix = ""
    current: Row | None = None

    for raw in SRC.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if (
            not line
            or line.startswith("=====")
            or line in IGNORE_LINES
            or line.startswith("DECIPHER |")
            or re.fullmatch(r"ANATOMY-+", line)
            or re.fullmatch(r"-\s*\d+\s*-", line)
        ):
            continue

        if "|" in line:
            parts = [part.strip() for part in line.split("|")]
            # topic | question type
            if len(parts) == 2 and normalize_heading(parts[1]) in QUESTION_TYPES:
                left = parts[0]
                if pending_topic_prefix:
                    left = f"{pending_topic_prefix} {left}".strip()
                    pending_topic_prefix = ""
                topic = left
                qtype = normalize_heading(parts[1])
                current = None
                continue

            # topic continuation | number | question | year
            if len(parts) >= 4 and parts[1].isdigit():
                left = parts[0]
                if left:
                    topic = f"{topic} {left}".strip() if topic else left
                current = Row(topic, qtype, parts[1], parts[2], " | ".join(parts[3:]))
                rows.append(current)
                continue

            # number | question | year
            if len(parts) >= 3 and parts[0].isdigit():
                current = Row(topic, qtype, parts[0], parts[1], " | ".join(parts[2:]))
                rows.append(current)
                continue

            # continuation question | wrapped year, e.g. anomalies. | Aug 14
            if len(parts) == 2 and current is not None and re.match(r"^(Jan|Feb|Mar|March|May|Jul|Aug|Sep|Nov)\b", parts[1]):
                current.question = f"{current.question} {parts[0]}".strip()
                current.year = f"{current.year} {parts[1]}".strip()
                continue

            # non-number | year, e.g. Sarcomere | Jul 17
            if len(parts) >= 2 and parts[-1]:
                current = Row(topic, qtype, "", " | ".join(parts[:-1]), parts[-1])
                rows.append(current)
                continue

        normalized = normalize_heading(line)
        if normalized in QUESTION_TYPES:
            qtype = normalized
            current = None
            continue

        if looks_like_topic(line):
            # Multi-line topic headings often split as BLOOD SUPPLY / OF BRAIN.
            if topic and line.startswith("OF "):
                topic = f"{topic} {line}"
            else:
                topic = line
            current = None
            continue

        if current is not None:
            # A continuation after a row can be either question text or wrapped years.
            if re.match(r"^(Jan|Feb|Mar|March|May|Jul|Aug|Sep|Nov)\b", line):
                current.year = f"{current.year} {line}".strip()
            else:
                current.question = f"{current.question} {line}".strip()
            continue

        # If an uppercase topic fragment appears before its qtype on next line.
        if line.isupper():
            pending_topic_prefix = line

    return rows


def build_html(rows: list[Row]) -> str:
    sections: list[str] = []
    grouped: dict[tuple[str, str], list[Row]] = {}
    order: list[tuple[str, str]] = []
    for row in rows:
        key = (row.topic or "UNSORTED", row.qtype or "")
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(row)

    for topic, qtype in order:
        body = []
        for row in grouped[(topic, qtype)]:
            body.append(
                "<tr>"
                f"<td>{html.escape(row.number)}</td>"
                f"<td>{html.escape(row.question)}</td>"
                f"<td>{html.escape(row.year)}</td>"
                "</tr>"
            )
        sections.append(
            "<section>"
            f"<h2>{html.escape(topic)}</h2>"
            f"<h3>{html.escape(qtype)}</h3>"
            "<table><thead><tr><th>No.</th><th>Question</th><th>Year</th></tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table>"
            "</section>"
        )

    return f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Decipher Anatomy Tabular</title>
<style>
@page {{ size: A4; margin: 14mm; }}
body {{ font-family: Arial, sans-serif; color: #111; font-size: 10pt; }}
h1 {{ font-size: 18pt; margin: 0 0 7mm; }}
h2 {{ font-size: 13pt; margin: 6mm 0 1.5mm; }}
h3 {{ font-size: 10pt; margin: 0 0 2mm; text-transform: uppercase; color: #374151; }}
section {{ break-inside: avoid; margin-bottom: 5mm; }}
table {{ width: 100%; border-collapse: collapse; table-layout: fixed; margin-bottom: 3mm; }}
thead {{ display: table-header-group; }}
tr {{ break-inside: avoid; }}
th, td {{ border: 1px solid #9ca3af; padding: 2.2mm; vertical-align: top; }}
th {{ background: #e5e7eb; text-align: left; }}
th:nth-child(1), td:nth-child(1) {{ width: 9%; text-align: center; }}
th:nth-child(2), td:nth-child(2) {{ width: 68%; }}
th:nth-child(3), td:nth-child(3) {{ width: 23%; }}
</style>
</head>
<body>
<h1>Decipher Anatomy Question Bank</h1>
{''.join(sections)}
</body>
</html>"""


def main() -> None:
    rows = parse()
    OUT_HTML.parent.mkdir(exist_ok=True)
    OUT_HTML.write_text(build_html(rows), encoding="utf-8")
    print(f"rows={len(rows)}")
    print(OUT_HTML)


if __name__ == "__main__":
    main()
