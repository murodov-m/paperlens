# tests/test_server.py
import tempfile, unittest, threading, json, urllib.request, urllib.error
from pathlib import Path
from http.server import HTTPServer
from unittest import mock
import server
import savant
import review
import papers as papers_mod


def serve(corpus_dir: Path, html: Path):
    httpd = HTTPServer(("127.0.0.1", 0), server.make_handler(corpus_dir, html))
    t = threading.Thread(target=httpd.handle_request, daemon=True)
    t.start()
    return httpd, t


class TestServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        (d / "a.txt").write_text("Title A\nbody", encoding="utf-8")
        self.html = d / "ui.html"
        self.html.write_text("<html></html>", encoding="utf-8")
        self.dir = d

    def tearDown(self):
        self.tmp.cleanup()

    def _request(self, path, data=None, headers=None):
        httpd, t = serve(self.dir, self.html)
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{httpd.server_port}{path}",
                data=data, headers=headers or {}, method="POST" if data is not None else "GET")
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        finally:
            httpd.server_close()
            t.join(timeout=5)

    def test_corpus_endpoint_lists_articles(self):
        data = self._request("/api/corpus")
        self.assertEqual(data["articles"][0]["id"], "a")
        self.assertEqual(data["stats"]["articles"], 1)

    def test_analyze_rejects_empty_corpus(self):
        with tempfile.TemporaryDirectory() as empty:
            httpd, t = serve(Path(empty), self.html)
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{httpd.server_port}/api/analyze",
                    data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 400)
                body = json.loads(ctx.exception.read())
                self.assertIn("empty", body["error"])
            finally:
                httpd.server_close()
                t.join(timeout=5)

    def test_analyze_requires_json_content_type(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._request("/api/analyze", data=b"{}")
        self.assertEqual(ctx.exception.code, 415)

    def test_analyze_success_returns_contradictions(self):
        payload = '{"contradictions": [{"claim": "n", "severity": "high", "sides": [{"article_id": "a", "quote": "q1"}, {"article_id": "a", "quote": "q2"}]}]}'
        with mock.patch("savant.chat", return_value=payload):
            data = self._request("/api/analyze", data=b"{}",
                                 headers={"Content-Type": "application/json"})
        self.assertEqual(data["contradictions"][0]["claim"], "n")
        self.assertIn("elapsed_s", data)

    def _serve_review(self):
        httpd = HTTPServer(("127.0.0.1", 0), server.make_handler(
            self.dir, self.html, self.dir / "papers", self.html.parent / "review.html"))
        t = threading.Thread(target=httpd.handle_request, daemon=True)
        t.start()
        return httpd, t

    def test_review_success_returns_report(self):
        papers_mod.save_paper(self.dir / "papers",
                              papers_mod.PaperMeta("2612.1", "T1", "A", 2026), "x" * 400)
        with mock.patch("review.call_savant", return_value='{"summary": "s"}'):
            httpd, t = self._serve_review()
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{httpd.server_port}/api/review",
                    data=b'{"question": "q"}',
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req) as r:
                    data = json.loads(r.read())
                self.assertEqual(data["report"]["summary"], "s")
                self.assertEqual(data["stats"]["papers"], 1)
            finally:
                httpd.server_close()
                t.join(timeout=5)

    def test_papers_endpoint_lists_corpus(self):
        papers_mod.save_paper(self.dir / "papers",
                              papers_mod.PaperMeta("2612.1", "T1", "A", 2026), "x" * 400)
        httpd, t = self._serve_review()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{httpd.server_port}/api/papers") as r:
                data = json.loads(r.read())
            self.assertEqual(data["papers"][0]["id"], "2612.1")
            self.assertEqual(data["stats"]["papers"], 1)
        finally:
            httpd.server_close()
            t.join(timeout=5)

    def test_review_rejects_empty_paper_corpus(self):
        with tempfile.TemporaryDirectory() as empty:
            httpd = HTTPServer(("127.0.0.1", 0), server.make_handler(
                self.dir, self.html, Path(empty), self.html.parent / "review.html"))
            t = threading.Thread(target=httpd.handle_request, daemon=True)
            t.start()
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{httpd.server_port}/api/review",
                    data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 400)
                self.assertIn("empty", json.loads(ctx.exception.read())["error"])
            finally:
                httpd.server_close()
                t.join(timeout=5)

    def test_review_error_returns_502_json(self):
        papers_mod.save_paper(self.dir / "papers",
                              papers_mod.PaperMeta("2612.1", "T1", "A", 2026), "x" * 400)
        with mock.patch("review.call_savant", side_effect=review.ReviewError("boom")):
            httpd, t = self._serve_review()
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{httpd.server_port}/api/review",
                    data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 502)
                self.assertIn("boom", json.loads(ctx.exception.read())["error"])
            finally:
                httpd.server_close()
                t.join(timeout=5)

    def test_analyze_savant_error_returns_502_json(self):
        with mock.patch("savant.chat", side_effect=savant.SavantError("boom")):
            httpd, t = serve(self.dir, self.html)
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{httpd.server_port}/api/analyze",
                    data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 502)
                body = json.loads(ctx.exception.read())
                self.assertIn("boom", body["error"])
            finally:
                httpd.server_close()
                t.join(timeout=5)
