# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Check an insight file before it feeds the thesis: pages, numbers, keys, consensus.

    uv run .claude/skills/lit-review/scripts/check_insight.py lit/insights/<section>.md

It reads lit/references.bib, lit/summaries/ and lit/converted/ (change with --lit DIR).
A claim is a sentence of prose or a row of a table, after the file's first "## " heading.
Its papers are the keys it names, or its authors ("Cotroneo et al."). It reports:

  NO PAGE        a claim with a number or a quote names a paper but gives no page
                 (a verification-log row, "(V12)", counts as a source)
  NO PAPER       a claim with a number gives a page but names no paper
  NOT IN PAPER   a number is not in the converted text of the paper the claim names
  WRONG PAGE     the number is in that paper, but not on any page the claim cites
  THIN CONSENSUS a row of the Consensus table rests on fewer than two papers
  FEW PAGES      fewer than half of the claims that name a paper give a page
  NO BIB / NO SUMMARY / NO TEXT  a cited key is missing from references.bib, summaries/
                 or converted/ (without converted text its numbers are not checked)

and ends with how many claims that name a paper also give a page.

The converted text of a key is converted/<key>.md, or the one file whose name contains the
key, or failing that its author and year (he2025 for he2025speed).

Exit code 1 when anything is reported, 0 otherwise. Like check_numbers.py it finds
suspects and proves nothing: a number on the right page can still carry the wrong meaning,
and nothing here can tell whether two papers measure the same thing. Reading decides.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_numbers", HERE / "check_numbers.py")
cn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cn)

KEY = re.compile(r"\b[a-z]+(?:19|20)\d\d[a-z]+\b")
LOG_REF = re.compile(r"[\[(]\s*[VC]\d+\b[^\])]*[\])]")
QUOTE = re.compile(r"[\"“][^\"”]{12,}[\"”]")
ABBREV = re.compile(r"(?:\bp|\bpp|\bal|e\.g|i\.e|\bvs|\bcf|\bFig|\bNo|\bEq)\.$")


def converted_file(key: str, folder: Path) -> Path | None:
    exact = folder / f"{key}.md"
    if exact.exists():
        return exact
    files = list(folder.glob("*.md"))
    for part in (key, re.sub(r"^([a-z]+(?:19|20)\d\d).*", r"\1", key)):
        hits = [f for f in files if part in f.stem.lower()]
        if len(hits) == 1:
            return hits[0]
    return None


def author_pattern(key: str) -> re.Pattern:
    """'cotroneo2025human' -> matches 'Cotroneo et al.' or 'Cotroneo and', spaces allowed."""
    name = re.match(r"[a-z]+", key).group(0)
    return re.compile(r"\b" + r"\s?".join(name) + r"\s+(?:et\s+al|and\b|\(\d{4})", re.I)


def claims(text: str) -> list[tuple[int, str, str]]:
    """(line number, section, claim) for every sentence and table row after the first ##."""
    out, section, para, start = [], "", [], 0
    lines = text.splitlines()
    begun = False

    def flush() -> None:
        nonlocal para
        if not para:
            return
        joined = " ".join(t for _, t in para)
        first = para[0][0]
        parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(\"“`\[])", joined)
        sentence = ""
        for part in parts:
            sentence = f"{sentence} {part}".strip()
            if ABBREV.search(sentence):
                continue
            out.append((first, section, sentence))
            sentence = ""
        if sentence:
            out.append((first, section, sentence))
        para = []

    for n, raw in enumerate(lines, 1):
        line = raw.strip()
        if line.startswith("## "):
            flush()
            begun, section = True, line[3:].strip()
            continue
        if not begun or line.startswith("#"):
            continue
        if line.startswith("|"):
            flush()
            nxt = lines[n].strip() if n < len(lines) else ""
            header = bool(re.fullmatch(r"\|[\s|:-]+", nxt))
            if not re.fullmatch(r"[\s|:-]+", line) and not header:
                out.append((n, section, line))
            continue
        line = re.sub(r"^>\s?", "", line)
        if not line:
            flush()
            continue
        para.append((n, line))
    flush()
    return out


def main() -> int:
    args = sys.argv[1:]
    lit = Path("lit")
    if "--lit" in args:
        i = args.index("--lit")
        lit = Path(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[2].strip())
        return 2
    insight = Path(args[0]).read_text(encoding="utf-8")
    bib_path, summaries, converted = lit / "references.bib", lit / "summaries", lit / "converted"
    bib = bib_path.read_text(encoding="utf-8") if bib_path.exists() else ""
    bib_keys = set(re.findall(r"@\w+\{([^,\s]+),", bib))
    summary_keys = {f.stem for f in summaries.glob("*.md")} if summaries.exists() else set()
    units = claims(insight)
    body = "\n".join(c for _, _, c in units)
    known = bib_keys | summary_keys
    keys = sorted(k for k in set(KEY.findall(body)) if not known or k in known)
    authors = {k: author_pattern(k) for k in keys}

    problems = 0

    def report(kind: str, text: str) -> None:
        nonlocal problems
        problems += 1
        print(f"{kind:<14} {text}")

    papers: dict[str, dict[int, str]] = {}
    for k in keys:
        if k not in bib_keys:
            report("NO BIB", f"{k}: not in {bib_path}")
        if k not in summary_keys and not any(k in s for s in summary_keys):
            report("NO SUMMARY", f"{k}: no file in {summaries}/")
        f = converted_file(k, converted) if converted.exists() else None
        if f is None:
            report("NO TEXT", f"{k}: no converted text in {converted}/, its numbers are not checked")
        else:
            raw = cn.pages_of(f.read_text(encoding="utf-8"))
            papers[k] = {p: re.sub(r"\s+", "", t) for p, t in raw.items()}

    naming, paged, numbers = 0, 0, 0
    prev_names: list[str] = []
    prev_line = -1
    for n, section, claim in units:
        names = [k for k in keys if k in claim or authors[k].search(claim)]
        if not names and not claim.startswith("|") and n == prev_line:
            names = prev_names  # a sentence that goes on about the paper of the one before
        prev_names, prev_line = names, n
        index = section.lower() == "key papers"  # an index of the summaries, not claims
        clean = cn.SKIP.sub(" ", claim)
        cited = cn.cited_pages(clean)
        sourced = bool(cited) or bool(LOG_REF.search(claim))
        found_numbers = [x for x in dict.fromkeys(cn.NUMBER.findall(clean))
                         if not re.fullmatch(r"(19|20)\d\d", x.rstrip("%"))]
        where = f"line {n}: {claim[:150]}"
        if names and not index:
            naming += 1
            paged += sourced
        if names and not index and not sourced and (found_numbers or QUOTE.search(claim)):
            report("NO PAGE", where)
        if not names and cited and found_numbers:
            report("NO PAPER", where)
        have = [k for k in names if k in papers]
        for x in found_numbers:
            numbers += 1
            if not have or len(have) < len(names):
                continue  # a paper without converted text may hold it
            bare = x.rstrip("%")
            forms = {x, x.replace(",", "")} | ({bare, bare.replace(",", "")} if "." in bare or "," in bare else set())
            found = {p for k in have for p, t in papers[k].items() if any(f in t for f in forms)}
            if not found:
                report("NOT IN PAPER", f"{x} ({', '.join(names)})\n               {where}")
            elif cited and not found & cited:
                report("WRONG PAGE", f"{x}: cited p. {', '.join(map(str, sorted(cited)))}, "
                                     f"found on p. {', '.join(map(str, sorted(found)[:5]))}\n               {where}")

    for n, section, claim in units:
        if section.lower() == "consensus" and claim.startswith("|"):
            cells = [c.strip() for c in claim.strip("|").split("|")]
            if len(cells) >= 2:
                cell_keys = {k for k in keys if k in cells[1] or authors[k].search(cells[1])}
                if len(cell_keys) < 2:
                    report("THIN CONSENSUS", f"line {n}: {cells[0][:90]} ({', '.join(sorted(cell_keys)) or 'no paper'})")

    if naming and paged * 2 < naming:
        report("FEW PAGES", f"only {paged} of {naming} claims that name a paper give a page: "
                            "the insight cannot be checked against the papers")
    share = f"{paged} of {naming}" if naming else "none"
    print(f"{len(keys)} papers, {numbers} numbers; claims naming a paper with a page or log row: {share}; "
          f"{problems} to look at")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
