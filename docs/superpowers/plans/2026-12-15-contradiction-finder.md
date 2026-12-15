# Contradiction Finder Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local web app that loads a news corpus, sends every article to SubQ Savant in ONE request, and shows contradictions between articles with side-by-side quotes.

**Architecture:** Python stdlib HTTP server (`server.py`) serves a single-page UI (`ui.html`) and a JSON API. `corpus.py` loads articles from `corpus/`. `analyze.py` builds the single mega-prompt and parses Savant's JSON reply. `savant.py` is the only module that talks to the SubQ API (OpenAI-compatible Chat Completions, base URL `https://api.subq.ai/v1`, model `subq-savant-1.4`). No third-party dependencies anywhere.

**Tech Stack:** Python 3.11 stdlib (`http.server`, `urllib.request`, `json`, `unittest`), vanilla HTML/CSS/JS.

**Spec:** Short design approved in conversation 2026-12-15 (no separate spec file; the design is the Architecture section above plus Global Constraints).

## Global Constraints

- Zero third-party dependencies; stdlib only.
- API key comes from env `SUBQ_API_KEY` (optionally loaded from a gitignored `.env`); it is NEVER written into tracked files.
- Base URL `https://api.subq.ai/v1`; model id `subq-savant-1.4`.
- Entire corpus goes in ONE request per analysis; no chunking, no retrieval.
- Contradiction JSON shape: `{"contradictions": [{"claim": str, "severity": "high"|"medium"|"low", "sides": [{"article_id": str, "quote": str}, ...]}]}` with at least 2 sides.
- Article id = filename without extension.

## Review Focus

- Empty corpus dir: app shows a friendly message, never calls the API.
- Model wraps JSON in markdown fences or returns malformed JSON: parse defensively, surface a readable error.
- Quotes containing newlines/quotes/unicode: round-trip through JSON untouched.
- Very large corpus: show estimated token count (~chars/4) in UI before spending the request.
- Duplicate or odd filenames: ids stay unique and stable.

---

### Task 1: Scaffold + corpus loading

**Files:**
- Create: `contradiction-finder/.gitignore`, `contradiction-finder/corpus.py`, `contradiction-finder/tests/test_corpus.py`, `contradiction-finder/corpus/` (dir), `contradiction-finder/README.md` (stub)

**Interfaces:**
- Produces: `Article` dataclass `(id: str, title: str, text: str)`; `load_corpus(directory: Path) -> list[Article]`; `corpus_stats(articles: list[Article]) -> dict` returning `{"articles": int, "chars": int, "est_tokens": int}`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_corpus.py
import tempfile, unittest
from pathlib import Path
from corpus import load_corpus, corpus_stats

class TestCorpus(unittest.TestCase):
    def test_loads_txt_files_with_title_from_first_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "daily-herald.txt"
            p.write_text("Tunnel collapse kills 12\n\nRescue crews worked through the night.", encoding="utf-8")
            arts = load_corpus(Path(d))
            self.assertEqual(len(arts), 1)
            self.assertEqual(arts[0].id, "daily-herald")
            self.assertEqual(arts[0].title, "Tunnel collapse kills 12")

    def test_empty_dir_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(load_corpus(Path(d)), [])

    def test_stats_estimate_tokens_as_chars_over_4(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.txt").write_text("T\n" + "x" * 400, encoding="utf-8")
            stats = corpus_stats(load_corpus(Path(d)))
            self.assertEqual(stats["articles"], 1)
            self.assertEqual(stats["chars"], 402)
            self.assertEqual(stats["est_tokens"], 100)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd contradiction-finder && python -m unittest tests.test_corpus -v`
Expected: FAIL, `ModuleNotFoundError: No module named 'corpus'`

- [ ] **Step 3: Implement `corpus.py`**

Read `*.txt`, `*.md` and `*.json` (`json` files: object with `title` and `text`) sorted by filename; id = stem; title = first non-empty line for txt/md; `est_tokens = chars // 4`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd contradiction-finder && python -m unittest tests.test_corpus -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Create `.gitignore` and commit**

`.gitignore`: `.env`, `__pycache__/`, `*.pyc`
```bash
git init && git add .gitignore corpus.py tests/test_corpus.py && git commit -m "feat: scaffold and corpus loading"
```

---

### Task 2: Savant client

**Files:**
- Create: `contradiction-finder/savant.py`, `contradiction-finder/tests/test_savant.py`

**Interfaces:**
- Produces: `chat(messages: list[dict], response_format: dict | None = None, max_tokens: int = 8000) -> str`; raises `SavantError` with the HTTP status and body snippet on failure; reads `SUBQ_API_KEY` (via `load_env()` which also reads `.env` if present).

- [ ] **Step 1: Write the failing test (HTTP mocked)**

```python
# tests/test_savant.py
import unittest, json
from unittest import mock
import savant

class FakeResp:
    def __init__(self, payload): self._p = json.dumps(payload).encode()
    def read(self): return self._p
    def __enter__(self): return self
    def __exit__(self, *a): pass

class TestSavant(unittest.TestCase):
    @mock.patch.dict("os.environ", {"SUBQ_API_KEY": "k-test"})
    @mock.patch("urllib.request.urlopen")
    def test_chat_posts_openai_payload_and_returns_content(self, urlopen):
        urlopen.return_value = FakeResp({"choices": [{"message": {"content": "hello"}}]})
        out = savant.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(out, "hello")
        req = urlopen.call_args[0][0]
        self.assertEqual(req.full_url, "https://api.subq.ai/v1/chat/completions")
        body = json.loads(req.data)
        self.assertEqual(body["model"], "subq-savant-1.4")
        self.assertEqual(body["messages"][0]["content"], "hi")

    @mock.patch.dict("os.environ", {}, clear=True)
    def test_missing_key_raises(self):
        with self.assertRaises(savant.SavantError):
            savant.chat([{"role": "user", "content": "hi"}])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd contradiction-finder && python -m unittest tests.test_savant -v`
Expected: FAIL, `ModuleNotFoundError: No module named 'savant'`

- [ ] **Step 3: Implement `savant.py`**

`urllib.request.Request("https://api.subq.ai/v1/chat/completions", data=json.dumps(payload).encode(), headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})`, 600s timeout, parse `choices[0].message.content`. Include `reasoning_effort: "high"` only when passed in payload (default omit). `load_env()` parses `.env` lines `KEY=VALUE` without overwriting existing env.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd contradiction-finder && python -m unittest tests.test_savant -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add savant.py tests/test_savant.py && git commit -m "feat: savant client"
```

---

### Task 3: Prompt building + contradiction parsing

**Files:**
- Create: `contradiction-finder/analyze.py`, `contradiction-finder/tests/test_analyze.py`

**Interfaces:**
- Consumes: `Article` from Task 1.
- Produces: `build_messages(articles: list[Article]) -> list[dict]`; `parse_contradictions(raw: str) -> list[dict]` (each `{"claim", "severity", "sides"}` with >=2 sides); raises `AnalyzeError` on unusable output.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_analyze.py
import unittest
from corpus import Article
import analyze

class TestAnalyze(unittest.TestCase):
    def test_prompt_contains_every_article_id_and_text(self):
        arts = [Article("a", "T1", "Alpha text"), Article("b", "T2", "Beta text")]
        msgs = analyze.build_messages(arts)
        joined = msgs[0]["content"] + msgs[1]["content"]
        for s in ("a", "b", "Alpha text", "Beta text"):
            self.assertIn(s, joined)

    def test_parses_fenced_json(self):
        raw = '```json\n{"contradictions": [{"claim": "death toll", "severity": "high", "sides": [{"article_id": "a", "quote": "12 dead"}, {"article_id": "b", "quote": "14 dead"}]}]}\n```'
        out = analyze.parse_contradictions(raw)
        self.assertEqual(out[0]["claim"], "death toll")
        self.assertEqual(len(out[0]["sides"]), 2)

    def test_drops_single_sided_and_raises_on_garbage(self):
        raw = '{"contradictions": [{"claim": "x", "severity": "low", "sides": [{"article_id": "a", "quote": "q"}]}]}'
        self.assertEqual(analyze.parse_contradictions(raw), [])
        with self.assertRaises(analyze.AnalyzeError):
            analyze.parse_contradictions("not json at all")
```

- [ ] **Step 2: Run to verify it fails**

Run: `cd contradiction-finder && python -m unittest tests.test_analyze -v`
Expected: FAIL, `ModuleNotFoundError: No module named 'analyze'`

- [ ] **Step 3: Implement `analyze.py`**

System prompt: expert fact-checker; instructions to compare only hard facts (numbers, names, dates, places, quotes), ignore tone/opinion, return ONLY JSON per Global Constraints shape, quote verbatim from the article text, prefer highest severity; article blocks formatted as `=== ARTICLE {id} ===\nTITLE: {title}\n{text}`; user message lists all articles. Parser: strip markdown fences, `json.loads`, validate list, drop entries with <2 valid sides, unknown severity -> "medium".

- [ ] **Step 4: Run to verify it passes**

Run: `cd contradiction-finder && python -m unittest tests.test_analyze -v`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add analyze.py tests/test_analyze.py && git commit -m "feat: prompt building and contradiction parsing"
```

---

### Task 4: HTTP server

**Files:**
- Create: `contradiction-finder/server.py`, `contradiction-finder/tests/test_server.py`

**Interfaces:**
- Consumes: `load_corpus`, `corpus_stats`, `build_messages`, `parse_contradictions`, `chat`.
- Produces: `make_handler(corpus_dir: Path, html_path: Path) -> type`; routes `GET /` (UI), `GET /api/corpus` -> `{"articles": [{"id","title","chars"}], "stats": {...}}`, `POST /api/analyze` -> `{"contradictions": [...], "stats": {...}, "elapsed_s": float}`; errors -> `{"error": str}` with 4xx/5xx. Runnable as `python server.py --port 8000 --corpus corpus`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_server.py
import tempfile, unittest, threading, json, urllib.request
from pathlib import Path
from http.server import HTTPServer
import server

class TestServer(unittest.TestCase):
    def test_corpus_endpoint_lists_articles(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.txt").write_text("Title A\nbody", encoding="utf-8")
            html = Path(d) / "ui.html"; html.write_text("<html></html>", encoding="utf-8")
            httpd = HTTPServer(("127.0.0.1", 0), server.make_handler(Path(d), html))
            t = threading.Thread(target=httpd.handle_request); t.start()
            with urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_port}/api/corpus") as r:
                data = json.loads(r.read())
            httpd.server_close(); t.join()
            self.assertEqual(data["articles"][0]["id"], "a")
            self.assertEqual(data["stats"]["articles"], 1)
```

- [ ] **Step 2: Run to verify it fails**

Run: `cd contradiction-finder && python -m unittest tests.test_server -v`
Expected: FAIL, `ModuleNotFoundError: No module named 'server'`

- [ ] **Step 3: Implement `server.py`**

`BaseHTTPRequestHandler` subclass; read `Content-Length` body on POST; on analyze: load corpus, reject empty with 400 `{"error": "corpus is empty"}`, call `chat(build_messages(arts), response_format={"type": "json_object"})`, parse, time it; catch exceptions -> 502 with message. Serve `ui.html` for `/`.

- [ ] **Step 4: Run to verify it passes**

Run: `cd contradiction-finder && python -m unittest tests.test_server -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add server.py tests/test_server.py && git commit -m "feat: http server with corpus and analyze endpoints"
```

---

### Task 5: Frontend

**Files:**
- Create: `contradiction-finder/ui.html`

**Interfaces:**
- Consumes: `GET /api/corpus`, `POST /api/analyze`.

- [ ] **Step 1: Build the page**

Dark, single screen: header with project name and corpus stats (`N articles · ~X tokens`), corpus list (file ids), big "Find contradictions" button, spinner while the one giant request runs, results as cards: severity badge (high red / medium amber / low grey), claim, then each side as a column with article id and the verbatim quote. Empty and error states render readable messages. All vanilla JS, no CDN.
- [ ] **Step 2: Manual check with sample corpus**

Run: `python server.py --port 8000` then open `http://localhost:8000` with 3 sample articles in `corpus/`; verify stats show and layout renders (Analysis may be skipped if no key in this step).
- [ ] **Step 3: Commit**

```bash
git add ui.html && git commit -m "feat: single-page UI"
```

---

### Task 6: Demo corpus, end-to-end run, README

**Files:**
- Create: `contradiction-finder/corpus/` 8 articles (fictional event, planted contradictions: death toll 12 vs 14, collapse date Feb 3 vs Feb 4, mayor's name, tunnel length), `contradiction-finder/.env.example`, `contradiction-finder/README.md` (replace stub)

**Interfaces:** none new.

- [ ] **Step 1: Write the demo corpus** (8 short articles, 150-400 words each, from invented outlets; at least 4 cross-article contradictions with exact conflicting quotes).
- [ ] **Step 2: End-to-end run against the real API**

Run: `$env:SUBQ_API_KEY="<key>"; python server.py --port 8000`, click analyze; expected: all 4 planted contradictions appear as cards with correct quotes, no crash.
- [ ] **Step 3: README**: what it is, screenshot placeholder, how to run, **how it uses Savant** (entire corpus in one request, why RAG can't do this), demo corpus note, API key setup via `.env.example`.
- [ ] **Step 4: Full test run + commit**

Run: `python -m unittest discover tests -v`; expected all PASS. Then `git add -A && git commit -m "feat: demo corpus, end-to-end verification, README"`.
