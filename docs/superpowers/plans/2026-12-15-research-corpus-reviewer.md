# Research Corpus Reviewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the Contradiction Finder repo into a Document Intelligence tool: fetch a research corpus from arXiv, send every full paper to SubQ Savant in ONE request, and render a structured literature review (themes, conflicts with quotes, gaps, methods, central papers, future directions).

**Architecture:** New `papers.py` (arXiv fetch + LaTeX cleanup + corpus loading), new `review.py` (mega-prompt + report parsing), new routes in `server.py`, new page `review.html`. The existing contradiction-finder flow stays untouched. Corpus = plain `.txt` papers with a metadata header, cached locally, never committed. Raw Savant replies cached under `.superpowers/cache/` (gitignored).

**Tech Stack:** Python 3.11 stdlib only (`urllib`, `tarfile`, `gzip`, `re`, `xml.etree`), vanilla HTML/JS, SubQ API `https://api.subq.ai/v1`, model `subq-savant-1.4`.

**Spec:** Approved short design in conversation 2026-12-15 (Research Corpus Reviewer: extend existing repo, demo corpus = cs.CL efficient long-context attention / KV-cache compression, one call at high reasoning, default research question "What are the main themes, conflicting findings, and open questions across this corpus?").

## Global Constraints

- Zero third-party dependencies; stdlib only.
- API key only from env `SUBQ_API_KEY` / gitignored `.env`.
- Paper full texts are NEVER committed; `fetch_papers.py` reproduces the corpus.
- Entire corpus in ONE request; a second call only if the first output truncates.
- Report JSON shape: `{"summary": str, "themes": [{"name": str, "description": str, "papers": [id]}], "conflicts": [{"claim": str, "sides": [{"paper_id": str, "section": str, "quote": str}]}], "gaps": [{"question": str, "why": str, "papers": [id]}], "methods": [str], "central_papers": [{"paper_id": str, "why": str}], "future_directions": [str]}`
- Paper id = arXiv id without version suffix.

## Review Focus

- Empty papers dir: UI says what to run, API returns 400, never calls Savant.
- A 600k-token prompt: UI shows the estimate before the user spends the call.
- LaTeX garbage (comments, macros, non-UTF8 bytes): cleaning never crashes, text stays readable.
- Truncated / fenced / malformed report JSON: readable error, no traceback.
- arXiv fetch failures (404, PDF-only source, network): one clear message, other papers keep going.

---

### Task 1: LaTeX cleanup with section markers

**Files:** Create `papers.py`, `tests/test_papers.py`

**Interfaces:**
- Produces: `clean_latex(tex: str) -> str` (strip comments `%`, unwrap common formatting macros, convert `\section{X}` -> `[SECTION: X]`, collapse whitespace, keep math roughly readable), `extract_sections(tex: str) -> str` alias used by fetch.

- [ ] **Step 1: failing tests** `tests/test_papers.py`:

```python
import unittest
import papers

class TestCleanLatex(unittest.TestCase):
    def test_strips_comments_but_not_escaped_percent(self):
        out = papers.clean_latex("Rate 50\\% good % this is a comment\nnext line")
        self.assertIn("50\\% good", out)
        self.assertNotIn("this is a comment", out)

    def test_section_becomes_marker(self):
        out = papers.clean_latex("\\section{Methods}\nWe ran 3 seeds.")
        self.assertIn("[SECTION: Methods]", out)
        self.assertIn("We ran 3 seeds.", out)

    def test_unwraps_common_macros(self):
        out = papers.clean_latex("\\textbf{bold} \\emph{ital} \\citep{key} \\url{http://x.y}")
        self.assertIn("bold", out)
        self.assertIn("ital", out)
        self.assertNotIn("\\citep", out)
        self.assertIn("http://x.y", out)

    def test_never_crashes_on_garbage(self):
        out = papers.clean_latex("\\begin{itemize}\n\\item one\n\\end{itemize}\n$$ x_1^2 $$\n\\unknown{a}{b}")
        self.assertIsInstance(out, str)
```

- [ ] **Step 2:** Run `python -m unittest tests.test_papers -v`; Expected: FAIL, `ModuleNotFoundError: No module named 'papers'`.
- [ ] **Step 3:** Implement `clean_latex` in `papers.py` (regex passes in this order: comments `(?<!\\)%.*`, `\section{..}`/`\subsection{..}` -> markers, `\cite..{..}`/`\ref{..}` removal, `\url{X}` -> X, `\textbf|emph|textit|texttt{X}` -> X, drop remaining `\command` but keep their braced argument text, collapse blank lines).
- [ ] **Step 4:** Run the tests; Expected: PASS (4 tests).
- [ ] **Step 5:** Commit `feat: latex cleanup for paper corpus`.

### Task 2: Paper corpus format, loader, arXiv fetch

**Files:** Create `fetch_papers.py`; Modify `papers.py`, `tests/test_papers.py`

**Interfaces:**
- Produces: `PaperMeta` dataclass `(arxiv_id, title, authors, year)`; `Paper` dataclass `(meta: PaperMeta, text: str)`; `save_paper(directory: Path, meta: PaperMeta, body: str) -> Path` writing header lines `# ARXIV: <id>`, `# TITLE:`, `# AUTHORS:`, `# YEAR:` then `[SECTION: ...]`-marked text; `load_papers(directory: Path) -> list[Paper]`; `papers_stats(papers) -> {"papers", "chars", "est_tokens"}`; CLI `python fetch_papers.py --query '"long-context" AND cat:cs.CL' --max 15` and `--ids 2612.22714,2612.22625`.

- [ ] **Step 1: failing tests** (append):

```python
from pathlib import Path
import tempfile

class TestCorpus(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            meta = papers.PaperMeta("2612.22714", "A Title", "A. Author, B. Author", 2026)
            papers.save_paper(Path(d), meta, "[SECTION: Intro]\nHello world.")
            loaded = papers.load_papers(Path(d))
            self.assertEqual(loaded[0].meta.arxiv_id, "2612.22714")
            self.assertEqual(loaded[0].meta.title, "A Title")
            self.assertIn("Hello world.", loaded[0].text)

    def test_stats(self):
        with tempfile.TemporaryDirectory() as d:
            papers.save_paper(Path(d), papers.PaperMeta("1", "T", "A", 2026), "x" * 400)
            stats = papers.papers_stats(papers.load_papers(Path(d)))
            self.assertEqual(stats["papers"], 1)
            self.assertEqual(stats["est_tokens"], stats["chars"] // 4)
```

- [ ] **Step 2:** Run tests; Expected: FAIL (`PaperMeta` missing).
- [ ] **Step 3:** Implement dataclasses, save/load, stats, and the arXiv fetch CLI: Atom API query -> for each entry fetch `https://arxiv.org/e-print/<id>` -> tarfile/gzip -> concatenate `.tex` (prefer `\documentclass` file first, skip `*.bbl`), `clean_latex`, `save_paper`. Skip papers whose source is a bare PDF with a printed warning; `time.sleep(3)` between arXiv requests; skip already-downloaded ids.
- [ ] **Step 4:** Run tests; Expected: PASS. Manual: `python fetch_papers.py --ids 2612.22714` writes one file under `papers/`.
- [ ] **Step 5:** Commit `feat: paper corpus format and arxiv fetch`.

### Task 3: Review prompt and report parsing

**Files:** Create `review.py`, `tests/test_review.py`

**Interfaces:**
- Consumes: `Paper` from Task 2.
- Produces: `build_messages(papers: list[Paper], question: str) -> list[dict]`; `parse_report(raw: str) -> dict` (validated per Global Constraints, missing sections default to empty, every conflict side needs paper_id+quote); raises `ReviewError`.

- [ ] **Step 1: failing tests:**

```python
import unittest
from papers import Paper, PaperMeta
import review

class TestReview(unittest.TestCase):
    def test_prompt_contains_metadata_sections_and_question(self):
        p = Paper(PaperMeta("2612.1", "Paper One", "A. Author", 2026), "[SECTION: Methods]\ntext body")
        msgs = review.build_messages([p], "What conflicts exist?")
        joined = msgs[0]["content"] + msgs[1]["content"]
        for s in ("2612.1", "Paper One", "A. Author", "[SECTION: Methods]", "What conflicts exist?"):
            self.assertIn(s, joined)

    def test_parses_report_and_defaults_missing_sections(self):
        raw = '{"summary": "s", "conflicts": [{"claim": "c", "sides": [{"paper_id": "a", "quote": "q1"}, {"paper_id": "b", "quote": "q2"}]}]}'
        rep = review.parse_report(raw)
        self.assertEqual(rep["summary"], "s")
        self.assertEqual(rep["themes"], [])
        self.assertEqual(len(rep["conflicts"][0]["sides"]), 2)

    def test_drops_incomplete_conflict_sides_and_raises_on_garbage(self):
        raw = '{"conflicts": [{"claim": "c", "sides": [{"paper_id": "a", "quote": "q1"}]}]}'
        self.assertEqual(review.parse_report(raw)["conflicts"], [])
        with self.assertRaises(review.ReviewError):
            review.parse_report("```json\n{oops\n```")
```

- [ ] **Step 2:** Run; Expected: FAIL, no module `review`.
- [ ] **Step 3:** Implement. System prompt: expert research synthesizer; rules (cite only given papers, verbatim quotes, conflicts need >=2 sides from different papers, no invented ids); JSON schema spelled out. `parse_report`: strip fences, `json.loads`, type-check each section, drop invalid conflict sides, require >=2 sides from distinct papers.
- [ ] **Step 4:** Run; Expected: PASS.
- [ ] **Step 5:** Commit `feat: review prompt and report parsing`.

### Task 4: Server routes for papers and review

**Files:** Modify `server.py`, `tests/test_server.py`

**Interfaces:**
- Produces: `GET /api/papers` -> `{"papers": [{"id","title","year","chars"}], "stats": {...}}`; `POST /api/review` (JSON body `{"question": str}`) -> `{"report": {...}, "stats": {...}, "elapsed_s": float}`; 400 on empty corpus; 502 on `ReviewError`/`SavantError`; `/review` serves `review.html`.

- [ ] **Step 1: failing tests** (append to `tests/test_server.py`): corpus endpoint with a papers dir containing one saved paper -> one entry; review POST with `mock.patch("review.call_savant", return_value='{"summary":"s"}')` -> 200 and `report.summary == "s"`; review POST on empty papers dir -> 400; review POST with `savant.chat` side effect SavantError -> 502. (Test helper writes a paper with `papers.save_paper`.)
- [ ] **Step 2:** Run; Expected: FAIL (no route / no `review.call_savant`).
- [ ] **Step 3:** Implement: `review.call_savant(papers, question) -> str` wrapping `savant.chat(..., reasoning_effort="high")` and caching the raw reply to `.superpowers/cache/<sha256(prompt)[:16]>.json` (`{"question", "papers", "raw"}`); server gets `--papers` dir arg (default `papers`), the two routes, and `/review` page serving; errors handled like the existing `/api/analyze`.
- [ ] **Step 4:** Run full suite; Expected: PASS.
- [ ] **Step 5:** Commit `feat: papers and review routes`.

### Task 5: Review UI

**Files:** Create `review.html`; Modify `ui.html` (nav link)

- [ ] **Step 1:** Build the page: header, paper list with titles/years, stats line (N papers, est tokens), research-question input (default question prefilled), Run button with spinner, rendered report sections (summary, themes, conflicts as cards with paper+section+quote per side, gaps, methods, central papers, future directions), error panel. Vanilla JS, no CDN, same dark style as `ui.html`.
- [ ] **Step 2:** Manual check: server running, open `http://127.0.0.1:8000/review` (corpus may be empty; layout and empty state must render).
- [ ] **Step 3:** Commit `feat: review page`.

### Task 6: Demo corpus, real run, README

**Files:** Modify `README.md`; Create `docs/demo-report.json`

- [ ] **Step 1:** Fetch the demo corpus: `python fetch_papers.py --query '"long-context" AND cat:cs.CL' --max 15` (no full texts committed).
- [ ] **Step 2:** Real run through the running server; save the returned report to `docs/demo-report.json`; verify conflicts cite papers that exist in the corpus.
- [ ] **Step 3:** README: new section for the Research Corpus Reviewer, the fetch command, approx token count used, and "Why long context matters here" (RAG would miss cross-paper contradictions; no chunks were used).
- [ ] **Step 4:** Full suite `python -m unittest discover -s tests -t . -v`; commit `feat: research corpus reviewer demo and docs`.
