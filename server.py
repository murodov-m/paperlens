"""Local web server: serves the UI and the corpus/analyze JSON API."""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import analyze
import corpus
import savant


def make_handler(corpus_dir: Path, html_path: Path):
    corpus_dir = Path(corpus_dir)
    html_path = Path(html_path)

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
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if self.path != "/api/analyze":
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
            if length:
                self.rfile.read(length)
            try:
                self._analyze()
            except Exception as e:  # never drop the connection without a JSON error
                self._send(500, {"error": f"internal error: {e}"})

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
    args = ap.parse_args()
    handler = make_handler(Path(args.corpus), Path(__file__).parent / "ui.html")
    httpd = HTTPServer(("127.0.0.1", args.port), handler)
    print(f"Contradiction Finder running at http://127.0.0.1:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
