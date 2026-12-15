"""Local web server: serves the UI and the corpus/analyze JSON API."""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import analyze
import corpus
import papers
import review
import savant

DEFAULT_QUESTION = "What are the main themes, conflicting findings, and open questions across this corpus?"


def make_handler(corpus_dir: Path, html_path: Path, papers_dir: Path | None = None,
                 review_html_path: Path | None = None):
    corpus_dir = Path(corpus_dir)
    html_path = Path(html_path)
    papers_dir = Path(papers_dir) if papers_dir else Path("papers")
    review_html = Path(review_html_path) if review_html_path else html_path.parent / "review.html"

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body, content_type: str = "application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                try:
                    self._send(200, html_path.read_bytes(), "text/html; charset=utf-8")
                except FileNotFoundError:
                    self._send(500, {"error": "ui.html is missing"})
            elif self.path == "/api/corpus":
                arts = corpus.load_corpus(corpus_dir)
                self._send(200, {
                    "articles": [{"id": a.id, "title": a.title, "chars": len(a.text)} for a in arts],
                    "stats": corpus.corpus_stats(arts),
                })
            elif self.path == "/review":
                try:
                    self._send(200, review_html.read_bytes(), "text/html; charset=utf-8")
                except FileNotFoundError:
                    self._send(500, {"error": "review.html is missing"})
            elif self.path == "/api/papers":
                loaded = papers.load_papers(papers_dir)
                self._send(200, {
                    "papers": [{"id": p.meta.arxiv_id, "title": p.meta.title,
                                "year": p.meta.year, "chars": len(p.text)} for p in loaded],
                    "stats": papers.papers_stats(loaded),
                })
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path not in ("/api/analyze", "/api/review"):
                self._send(404, {"error": "not found"})
                return
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype != "application/json":
                self._send(415, {"error": "Content-Type must be application/json"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            raw_body = self.rfile.read(length) if length else b""
            try:
                if self.path == "/api/analyze":
                    self._analyze()
                else:
                    self._review(raw_body)
            except Exception as e:  # never drop the connection without a JSON error
                self._send(500, {"error": f"internal error: {e}"})

        def _review(self, raw_body: bytes):
            try:
                body = json.loads(raw_body or b"{}")
            except json.JSONDecodeError:
                self._send(400, {"error": 'body must be JSON, e.g. {"question": "..."}'})
                return
            question = str(body.get("question") or DEFAULT_QUESTION)
            loaded = papers.load_papers(papers_dir)
            if not loaded:
                self._send(400, {"error": "paper corpus is empty - run fetch_papers.py first"})
                return
            started = time.time()
            try:
                raw = review.call_savant(loaded, question)
                report = review.parse_report(raw)
            except (savant.SavantError, review.ReviewError) as e:
                self._send(502, {"error": str(e)})
                return
            self._send(200, {
                "report": report,
                "stats": papers.papers_stats(loaded),
                "elapsed_s": round(time.time() - started, 1),
            })

        def _analyze(self):
            arts = corpus.load_corpus(corpus_dir)
            if not arts:
                self._send(400, {"error": "corpus is empty - add articles to the corpus folder"})
                return
            started = time.time()
            try:
                raw = savant.chat(
                    analyze.build_messages(arts),
                    response_format={"type": "json_object"},
                )
                contradictions = analyze.parse_contradictions(raw)
            except (savant.SavantError, analyze.AnalyzeError) as e:
                self._send(502, {"error": str(e)})
                return
            self._send(200, {
                "contradictions": contradictions,
                "stats": corpus.corpus_stats(arts),
                "elapsed_s": round(time.time() - started, 1),
            })

        def log_message(self, *args):
            pass

    return Handler


def main():
    ap = argparse.ArgumentParser(description="Contradiction Finder")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--corpus", default="corpus")
    ap.add_argument("--papers", default="papers")
    args = ap.parse_args()
    handler = make_handler(
        Path(args.corpus), Path(__file__).parent / "ui.html",
        Path(args.papers), Path(__file__).parent / "review.html",
    )
    httpd = HTTPServer(("127.0.0.1", args.port), handler)
    print(f"Contradiction Finder running at http://127.0.0.1:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
