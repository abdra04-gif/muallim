# Thesis literature review

This repository holds one thesis and its literature review. The workflow is the
`lit-review` skill: read `.claude/skills/lit-review/SKILL.md` before any work in `lit/`.
Claude Code and opencode load it as a skill on their own; other agents read it from that
path.

## Rules

- Read `lit/topic.md` before any literature task. If it still has placeholders, fill it
  with the student first: research questions, chapter section map, topic codes.
- Never read a PDF directly. Convert it first, with page markers, then read the Markdown:
  `uv run .claude/skills/lit-review/scripts/convert_pdf.py lit/pdfs/<file>.pdf`
  (writes `lit/converted/<file>.md` with `<!-- page N -->` before each page).
- Read a converted paper a few pages at a time, never the whole file in one read:
  `grep -n '<!-- page' lit/converted/<file>.md` gives the line where each page starts;
  read about three pages per step and append the findings, with their pages, to
  `lit/summaries/<key>.notes.md` before reading on. Write the summary from that file. A
  whole paper (20,000 to 40,000 tokens) can overflow a small model's context window, and
  notes kept only in the conversation are lost when the agent compacts it.
- Every finding and quote in a summary carries a page number. Before a summary is done,
  run `uv run .claude/skills/lit-review/scripts/check_numbers.py lit/summaries/<key>.md lit/converted/<file>.md`,
  fix or justify every number it flags, and log each in `lit/insights/verification.md`.
- No BibTeX entry without checking it through paper-search MCP (`search_crossref` or
  `get_crossref_paper_by_doi`). Without MCP, query CrossRef directly:
  `curl -s https://api.crossref.org/works/<DOI>`. An empty answer (`{}`) from the MCP tool usually
  means CrossRef refused it with a rate limit (429): the tool shares one contact address
  with all its users and reports the error as "not found". Wait a few seconds and retry
  once, then use that curl call. An empty answer is never evidence that a paper does not exist. Never copy metadata from a
  PDF title page, and never report a record no tool returned.
- No insight claim reaches the thesis without a row in `lit/insights/verification.md`.
  Before that, run `uv run .claude/skills/lit-review/scripts/check_insight.py lit/insights/<file>.md`
  and fix or justify every flag.
  Check by grep and DOI lookup first; ask another model only for what grep cannot settle.
- Update `lit/status.md` in the same turn as the work it records.
- Drafts in `work/` are the student's to rewrite. Do not present generated paragraphs as
  final text.

## Writing

Thesis text, summaries and insights are in English. Plain academic prose: no em-dashes,
no emoji, no bullet lists that open every item with a bolded phrase, no "delve",
"leverage", "robust" or "comprehensive".
