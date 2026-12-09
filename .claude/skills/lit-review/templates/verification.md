# Verification log

Every load-bearing claim in `insights/` (each number, each quote, each "X shows Y") gets one
row before it reaches the thesis, and so does every number `.claude/skills/lit-review/scripts/check_numbers.py` flags
in a summary. Check deterministically first: grep the converted text,
resolve the DOI. A second model from another vendor only for what grep cannot settle.

One fact per row: a number and the definition of its metric are two rows, each with its
own page. Grep the claim's number or key word to find the passage, then read the hit:
`verbatim` (the passage says it as written) · `partial` (paraphrased or rounded: fix the
wording to match the source) · `not found` (no passage: give a second model the section the
summary cites, or reread it, then rewrite or drop). Result of a DOI lookup: `match` or `mismatch` (authors,
title, year). Nothing `not found` or `mismatch` is kept on trust.

| # | Claim | Key | Check | Result | Where | Action |
|---|-------|-----|-------|--------|-------|--------|
| V1 | Code Complexity +41.64% after Cursor adoption | `he2025speed` | `grep -n "41.64" lit/converted/aiqa_16_he2025_*.md` | verbatim | line 220, p. 7 Table 2 | none |
| V2 | Code Complexity: "Overall cognitive complexity", per SonarQube | `he2025speed` | `grep -n "cognitive" lit/converted/aiqa_16_he2025_*.md` | verbatim | line 144, p. 5 | name the metric in the insight |
| V3 | draft reference: authors Muske, Serebrenik | `guo2023falsepositives` | `get_crossref_paper_by_doi` 10.1109/TSE.2023.3329667 | mismatch | CrossRef: Guo, Tan, Liu et al. | authors corrected in the draft and `references.bib` |
