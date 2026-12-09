---
name: lit-review
description: Literature review pipeline for a diploma student - inventory, search and download, summarise, snowball, synthesise, then feed the thesis. Use when working in any student's lit/ folder, or when asked to find, download, summarise, score or synthesise papers for a thesis chapter, or to update a download list of missing PDFs.
---

# Literature review

One pipeline for one thesis. Everything specific to this thesis lives in `lit/topic.md`:
the title, research questions, the hypothesised contribution, the chapter section map, topic
codes for filenames, and the relevance scoring dimensions.

Every step reads something small enough to fit in a context window and writes something
the student can check in five minutes with search: text instead of the PDF, a summary
instead of the paper, an insight instead of all the summaries.

**Read `lit/topic.md` first, every time.** If it is missing or still has
placeholders, fill it with the student before searching for anything. A literature review
without a defined section map produces a pile of PDFs, not a chapter.

## Layout

```
lit/
├── topic.md          # ← per-student parameters; read this first
├── status.md         # paper inventory and progress, the single source of truth
├── download.md       # missing PDFs to fetch by hand, priority order
├── readings.md       # prioritised reading list, Tier 1/2/3
├── snowball.md       # backward and forward reference tracking
├── references.bib    # verified BibTeX, keys match status.md exactly
├── pdfs/             # downloaded papers and books
├── converted/        # PDF to Markdown
├── summaries/        # one file per paper, <key>.md
└── insights/         # cross-paper synthesis, one file per chapter section
```

Templates live in this skill's `templates/`. The tracking files in `lit/` started as
copies of them; summaries and insights are created from the templates each time. Never edit
a template to fit one paper; change the summary instead.

## Pipeline

```
1 Inventory    → status.md
2 Search       → pdfs/ + converted/, whatever cannot be fetched → download.md
3 Summarise    → summaries/
4 Snowball     → snowball.md, loops back to 2
5 Synthesise   → insights/, then verify → insights/verification.md
6 Write        → thesis sections in work/
```

Phases are resumable. To resume, read `status.md`, then `readings.md`, then any
`insights/*.md`.

### Phase 1 — Inventory

Before searching for anything, check what is already there: `pdfs/`, `summaries/`,
`readings.md`, and any thesis draft in `work/`. Only search for what is genuinely missing.

`status.md` is one table:

| # | Key | Title | Section | PDF | Converted | Summary | BibTeX | Relevance |
|---|-----|-------|---------|-----|-----------|---------|--------|-----------|

Update it after every phase, per paper. It is the only place that knows the true state.

### Phase 2 — Search and download

Search in three tiers, narrow to broad, using the queries in the student's `topic.md`:

1. Core: the exact intersection of the thesis topic.
2. Technical: the individual techniques, patterns and tools.
3. Broad: the surrounding field, for foundations and surveys.

MCP tool priority: `search_semantic` (cross-database, citations, year filters), then
`search_arxiv` (CS preprints), then `search_crossref` (DOI and metadata validation).

Do not use `search_google_scholar`. Google Scholar has no API: the tool reads its web page,
and Google blocks automated readers, so an empty result often means the request was
refused, not that nothing exists. Google Scholar is for the student, in a browser.

Prefer well-cited work for foundations. Citation count is the cheapest available proxy for
what the field considers settled, and it is what the supervisor will ask about.

A DOI proves that a paper exists, not that it belongs in a thesis. Before a paper goes into
`status.md`, check its venue (the CORE portal for conferences, SCImago for journals) and the
inclusion rules in `topic.md`: a preprint needs the citations and the method section they
ask for, and a paper from a journal outside the field needs a reason to stay. In our test
every identifier seven agents chose was real; some of the papers still did not meet the
rules.

One search is a start, not the review. The models we tested chose different sets from the
same queries, and none found the studies a query did not ask for. After the first papers
are read, sharpen the queries in `topic.md`, add the anchors they point to, and snowball
(Phase 4).

Download with `download_arxiv` / `download_semantic` into `lit/pdfs/`, then
rename to `<topic>_<NN>_<author><year>_<description>.pdf` using the topic codes from
`topic.md`.

#### Missing PDFs go to download.md

Anything that cannot be fetched automatically, because it is paywalled, behind a publisher
login, or has no open-access copy, is written into `lit/download.md` instead of
being reported in chat and forgotten. Before you decide there is no open-access copy, search
arXiv for the title: a paywalled paper often has its preprint there, which an open-access
lookup by DOI misses.

That file is the student's fetch queue, so keep it strictly to Author, Year, Title, URL:

- **Missing papers stay at the top of the page**, ordered by priority, so the list is
  actionable without scrolling. Highest priority is whatever blocks the section the student
  is writing next.
- A row moves down to "Got it" only once the PDF is actually in `pdfs/`.
- The URL column is never empty: a DOI link where one exists, otherwise the best direct
  link, otherwise a Google Scholar search link.
- No status columns, no notes, no commentary. Four columns, priority order.

Re-sort the list whenever priorities change. Update it in the same turn as the search that
found the gap, never "later".

#### Convert before reading

Never use the Read tool on a PDF:

```bash
uv run .claude/skills/lit-review/scripts/convert_pdf.py lit/pdfs/paper.pdf lit/converted/paper.md
```

Use the page-marked converter. It runs anydoc page by page, so the output keeps anydoc's
reading order and its refusal of scanned pages, and adds `<!-- page N -->` before each
page. Summaries cite page numbers; without the markers there is nothing to take them from.
Exit code 3 lists pages that could not be converted (usually scans).

#### Read in pieces

A converted paper is often 20,000 to 40,000 tokens. Read it a few pages at a time:
`grep -n '<!-- page' lit/converted/paper.md` lists the line where each page starts; read
about three pages (or 300 lines) per step, append each finding with its page number to
`lit/summaries/<key>.notes.md`, and write the summary from that file. A model with a large
context window loses nothing by reading this way. A model with a 16k or 32k window fails,
often silently, when one read overflows it; and when the agent compacts a long
conversation, notes kept only in the conversation are gone and the paper is read again.
Notes in a file survive.


`-o` takes a file path, not a directory. Passing a directory fails with `EISDIR`.

### Phase 3 — Summarise

One file per paper in `summaries/<key>.md`, from the template matching its tier:

| Tier | Template | Depth |
|---|---|---|
| 1 Must-read | `templates/summary_full.md` | Full read: contribution, method, findings, quotes, limitations, snowball refs |
| 2 Key sections | `templates/summary_partial.md` | Abstract, method, results |
| 3 Skim | `templates/summary_skim.md` | Abstract and conclusion only |

Keep a full summary near one page, about 1,000 words. The point of a summary is that a
person can check it against the paper in five minutes; a summary as long as the paper
cannot be checked and saves nothing. Every finding and every quote carries a page number.

Every summary scores relevance on the dimensions in `topic.md`, 0 to 5 each. The scoring
guide: 5 is core and directly reusable, 3 is useful background, 1 is a keyword match only.
Give each score a reason with a page, so the student can check it; a score without one has
to be redone by hand.

If `topic.md` has no research questions or dimensions yet, write "pending" for relevance,
verdict and section, and score nothing. Never invent dimensions or research questions to
score against: a score against a blank topic file is invented.

Fill only what you looked up. A venue rank (CORE, SCImago quartile), a citation count or a
publication status you did not check is written "not checked", never guessed.

The `/notebooklm` skill helps extract quotes, reported challenges and evaluation metrics
from a paper without rereading it whole.

#### Check before you finish

A summary is not done until its numbers are checked against the paper:

```bash
uv run .claude/skills/lit-review/scripts/check_numbers.py lit/summaries/<key>.md lit/converted/<file>.md
```

It lists every number in the summary that is not in the paper (NOT FOUND, with a hint
when the same digits appear with the decimal point moved: a changed unit or scale), every
number that is in the paper but not on the page the line cites (WRONG PAGE), and every
rounded number (ROUNDED). For each one, reread that page and either correct the summary,
keep it with the reason (a deliberate rounding, a value computed from the paper's numbers,
with the formula), or drop the claim. Log each case as a row in
`lit/insights/verification.md`. Run the script again until it reports nothing to fix.

The script only finds suspects. A number it passes can still carry the wrong meaning (a
standard error called a confidence interval, a log-point effect called a percentage), so
read each number's sentence against its table once more.

Quotes need their own check: the script checks numbers, not wording. `grep` each quote in
the converted paper. A quote is the paper's exact words: mark any words left out with "...",
never join two passages into one, and never add a word inside the quotation marks.

### Phase 4 — Snowball

After each Tier 1 or 2 summary, harvest its references into `snowball.md`.

Backward: which works does it cite. Forward: what cites it, via Semantic Scholar or Google
Scholar "cited by". A work cited by three or more of the papers already in `status.md` is
high priority, and almost always a foundation the review cannot omit. High-priority
snowball hits that are not open access go straight into `download.md`.

Stop when the foundational gaps in `topic.md` are filled and new papers stop changing the
insight files.

### Phase 5 — Synthesise

One file per chapter section in `insights/`, from `templates/insight_topic.md`. A synthesis
needs at least three papers, and states: consensus with the papers supporting it,
contradictions with the thesis's chosen position, gaps relevant to the research questions,
and what to adopt, adapt or avoid.

Every claim names its paper and page, as in a summary: `key` (p. N). The draft paragraph
too: a claim without a page cannot be checked, and the student who rewrites the paragraph
has to find every source again. A consensus needs at least two papers that say it; one
paper is a finding, not a consensus.

In Gaps, say for each gap whether the hypothesised contribution in `topic.md` closes it, partly
or not at all. If the papers show that the contribution is already done, or cannot be done
as planned, say so to the student: the contribution is revised there, not in the insight.

In Contradictions, give each side's metric and tool, level and design, and answer "Same
measure?". Two results on different metrics or at different levels are not yet a
contradiction. Without this column no model we tested noticed that two "complexity"
results were different metrics; with it, every one did.

The insight file ends with a draft paragraph for the chapter. That paragraph is the point
of the whole pipeline.

#### Verify before writing

Before an insight feeds the thesis, check its load-bearing claims (every number, every
quote, every "X shows Y") and log each one in `insights/verification.md`, created from
`templates/verification.md`. Three layers,
cheapest and most deterministic first:

1. **Deterministic.** Run
   `uv run .claude/skills/lit-review/scripts/check_insight.py lit/insights/<file>.md`: it
   flags claims without a page, numbers not in the paper the claim names or not on its
   page, one-paper consensus rows, and keys missing from `references.bib`, `summaries/` or
   `converted/`. Fix or justify each flag. `grep` every quote in `converted/`; resolve the
   DOI with `get_crossref_paper_by_doi` or `search_crossref` and compare the authors.
   Record file and line.
2. **A different LLM**, from another vendor, for what grep cannot settle. Give it the
   insight, its `verification.md`, the summaries and the converted papers (without the log
   it reports the insight's log rows as missing), and ask it to list problems only, with
   file and page, for every comparison, every "more" or "less" and every description of a
   study's design:
   - Same thing? Do the compared results measure the same metric, at the same level
     (function, file, repository), on the same kind of code?
   - Mean, median or a few cases? Is a "more" a mean that a few cases drive?
   - Design? Randomised experiment, observational study or phase, or benchmark, and does
     the insight call it what it is?
   - Robust? Does the result hold across the paper's estimators or models, and does the
     paper give other figures for it?
   - Supported? Does each consensus rest on two papers that really say it? Is every
     "only", "none", "first" or "no paper" true of all the papers, not just the one in
     view?
   It flags; it does not certify. Log each flag and what was done about it.
   Synthesis is where the models we tested differed most: every number was right in all
   of them, the reasoning was not (github.com/agilebotanist/lit-review-starter, folder docs/example/5-synthesise). In that
   test a cheap reviewer found most mean-for-median and design errors for a few cents,
   but most of them missed a metric mismatch. A model checking its own insight, without
   knowing it was its own, found about as many errors as in the others' insights, and even
   the strongest missed one of its own; the gain from another vendor is that two models
   miss different things. Use two reviewers from different vendors when the section
   matters: together they found most of what either missed. Which models did well:
   file docs/setup/routes.md in github.com/agilebotanist/lit-review-starter.
3. **The student** judges whether the source supports the argument, and signs off.

One line per claim, one fact per line: id, claim, source key, result (grep: verbatim / partial / not found; DOI: match / mismatch),
`file:line`, action. A claim that is not found is rewritten or dropped, never kept on
trust. If grep can answer it, grep answers it.

### Phase 6 — Write

Feed `insights/` into the thesis sections in `work/`. Every research question
must have supporting literature, and every claim in the chapter must trace to a key in
`references.bib`.

## references.bib

Verify metadata with MCP before adding an entry. Never transcribe it from a PDF's title
page, which is where wrong years and mangled venue names come from.

```
search_crossref(query="exact title")   or   get_crossref_paper_by_doi(doi="10.xxxx/...")
```

A preprint with no CrossRef record is verified on arXiv (`search_arxiv`, or the arXiv
abstract page by its ID): title, authors and year as arXiv gives them.

Cite the published version when one exists, with its DOI, and keep the preprint's arXiv ID
in `eprint` or a note; search CrossRef by the preprint's title before settling for the
preprint. A study published twice (a conference paper and a later journal version) is one
entry, the version you read, with the other noted.

Every entry: author, title, year, and a venue field. DOI where one exists, `eprint` for
arXiv preprints. Key format `authorYYYYkeyword`, matching `status.md` exactly. No duplicates.

## Rules

1. Read `topic.md` before anything else.
2. Never read a PDF directly. Convert first.
3. A paper that cannot be downloaded goes into `download.md` in the same turn, at the top,
   in priority order.
4. `status.md` is updated in the same turn as the work it records, not later.
5. No BibTeX entry without verification: CrossRef through MCP, or arXiv for a preprint with no
   CrossRef record.
6. Summaries and insights are English, and follow the writing rules in the root `AGENTS.md`.
7. Never edit a template to fit one paper.
8. No insight claim reaches the thesis without a line in `insights/verification.md`.
