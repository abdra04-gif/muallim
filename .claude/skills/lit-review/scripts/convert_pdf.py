# /// script
# requires-python = ">=3.10"
# dependencies = ["pypdf>=4"]
# ///
"""Convert a PDF to Markdown with page markers, one anydoc call per page.

    uv run .claude/skills/lit-review/scripts/convert_pdf.py lit/pdfs/<file>.pdf [lit/converted/<file>.md]

anydoc reads multi-column layouts in reading order and refuses scanned pages instead of
inventing text, but it drops page boundaries. Summaries need page numbers, so this script
splits the PDF, converts each page, and writes `<!-- page N -->` before each one.
"""
import subprocess, sys, tempfile
from pathlib import Path
from pypdf import PdfReader, PdfWriter

src = Path(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("lit/converted") / (src.stem + ".md")
reader = PdfReader(src)
parts, failed = [], []
with tempfile.TemporaryDirectory() as tmp:
    for i, page in enumerate(reader.pages, 1):
        one = Path(tmp) / f"p{i}.pdf"
        w = PdfWriter(); w.add_page(page); w.write(one)
        r = subprocess.run(["npx", "-y", "@firecrawl/anydoc@0.2.5", str(one)], capture_output=True, text=True)
        if r.returncode != 0:
            failed.append(i)
            parts.append(f"<!-- page {i} -->\n\n[page {i} not converted: {r.stderr.strip()[:200]}]\n")
        else:
            parts.append(f"<!-- page {i} -->\n\n{r.stdout.strip()}\n")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("\n".join(parts), encoding="utf-8")
print(f"{src.name}: {len(reader.pages)} pages -> {out}")
if failed:
    print(f"pages not converted (scanned or unreadable): {failed}", file=sys.stderr)
    sys.exit(3)
