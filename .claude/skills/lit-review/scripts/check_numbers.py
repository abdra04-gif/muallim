# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Check every number in a summary against the converted paper.

    uv run .claude/skills/lit-review/scripts/check_numbers.py lit/summaries/<key>.md lit/converted/<file>.md

For each decimal (28.58), comma-grouped number (1,380) and percentage (55%) in the
summary, it looks the number up in the converted text, which must have <!-- page N -->
markers (convert_pdf.py writes them). It reports:

  NOT FOUND   the number is nowhere in the paper; when the same digits appear with the
              decimal point elsewhere (10.63 against 0.1063), it says so: a unit or
              scale was probably changed
  WRONG PAGE  the number is in the paper, but not on any page the line cites (p. 7,
              pp. 7-8)
  ROUNDED     a shorter form of a number in the paper (14% for 14.12%): check that the
              rounding is intended

Exit code 1 when anything is NOT FOUND or on a WRONG PAGE, 0 otherwise. The script finds
suspects; deciding what is wrong is reading the page. A number it passes can still be
used with the wrong meaning.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

NUMBER = re.compile(r"(?<![\w.,])(\d+\.\d+%?|\d{1,3}(?:,\d{3})+%?|\d+%)")
CITATION = re.compile(r"\bpp?\.\s*(\d+)(?:\s*(?:[-–]|to)\s*(\d+))?((?:\s*(?:,|and)\s*\d+(?![\d.,%]))*)")
SKIP = re.compile(r"https?://\S+|\b10\.\d{4,}/\S+|arXiv:\s*\d+\.\d+|\b(?:19|20)\d\d-\d\d-\d\d\b|\bp\s*[<>=≤≥]\s*0?\.\d+")
MARKER = re.compile(r"<!--\s*page\s+(\d+)\s*-->")
# numbers in the paper may be glued to a word ("to27.22%" once spaces are gone): look at the
# text with its spaces, and only refuse a digit, point or comma before the number
SOURCE_NUMBER = re.compile(r"(?<![\d.,])(\d+\.\d+%?|\d{1,3}(?:,\d{3})+%?|\d+%)")


def pages_of(converted: str) -> dict[int, str]:
    """Page number -> page text as converted."""
    # an italic number in the PDF may come out with its point in emphasis ("0*.*66"): join it
    converted = re.sub(r"(?<=\d)[*_]*([.,])[*_]*(?=\d)", r"\1", converted)
    parts = MARKER.split(converted)  # [before, "1", page 1, "2", page 2, ...]
    pages = {0: parts[0]}
    for number, text in zip(parts[1::2], parts[2::2]):
        pages[int(number)] = pages.get(int(number), "") + text
    return pages


def value(n: str) -> float:
    return float(n.rstrip("%").replace(",", ""))


def rounds_to(source: str, shown: str) -> bool:
    """True when the paper's number, rounded to the summary's precision, gives the summary's."""
    places = len(shown.rstrip("%").split(".")[1]) if "." in shown else 0
    return len(source.rstrip("%")) > len(shown.rstrip("%")) and \
        abs(value(source) - value(shown)) <= 0.5 * 10 ** -places + 1e-9


def cited_pages(line: str) -> set[int]:
    cited: set[int] = set()
    for m in CITATION.finditer(line):
        start = int(m.group(1))
        end = int(m.group(2)) if m.group(2) else start
        cited.update(range(start, max(start, end) + 1))
        for extra in re.findall(r"\d+", m.group(3) or ""):
            cited.add(int(extra))
    return cited


def digits(n: str) -> str:
    return re.sub(r"\D", "", n).lstrip("0")


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    summary = Path(sys.argv[1]).read_text(encoding="utf-8")
    raw = pages_of(Path(sys.argv[2]).read_text(encoding="utf-8"))
    if len(raw) < 2:
        print("no <!-- page N --> markers in the converted file: convert it with convert_pdf.py")
        return 2
    pages = {p: re.sub(r"\s+", "", t) for p, t in raw.items()}  # anydoc may drop spaces
    source_numbers = {(n, p) for p, t in raw.items() for n in SOURCE_NUMBER.findall(t)}

    problems = 0
    checked = 0
    for lineno, line in enumerate(summary.splitlines(), 1):
        text = SKIP.sub(" ", line)
        cited = cited_pages(text)
        for n in dict.fromkeys(NUMBER.findall(text)):
            checked += 1
            bare = n.rstrip("%")
            # "28.58%" may stand as "28.58" in a table; a bare "14" from "14%" would match any 14
            forms = {n, n.replace(",", "")} | ({bare, bare.replace(",", "")} if "." in bare or "," in bare else set())
            found = sorted(p for p, t in pages.items() if any(f in t for f in forms))
            where = f"  line {lineno}: {line.strip()[:160]}"
            if found:
                if cited and not set(found) & cited:
                    problems += 1
                    print(f"WRONG PAGE  {n}: cited p. {', '.join(map(str, sorted(cited)))}, "
                          f"found on p. {', '.join(map(str, found))}\n{where}")
                continue
            longer = sorted({(s, p) for s, p in source_numbers
                             if rounds_to(s, n) and s.endswith("%") == n.endswith("%")},
                            key=lambda sp: (sp[1] not in cited, sp[1]))  # cited pages first
            if longer:
                shown = ", ".join(f"{s} (p. {p})" for s, p in longer[:3])
                print(f"ROUNDED     {n}: the paper has {shown}\n{where}")
                continue
            problems += 1
            same = sorted({(s, p) for s, p in source_numbers
                           if digits(s) == digits(n) and s.rstrip("%") != bare})
            hint = ""
            if same:
                shown = ", ".join(f"{s} (p. {p})" for s, p in same[:3])
                hint = f"; same digits as {shown}: unit or scale changed?"
            print(f"NOT FOUND   {n}{hint}\n{where}")
    print(f"{checked} numbers checked, {problems} to fix")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
