import tempfile, unittest, threading, json, urllib.request, urllib.error
from pathlib import Path
from http.server import HTTPServer
from unittest import mock
import server
import savant
import review
import papers as papers_mod


def serve(papers_dir: Path, html: Path):
    httpd = HTTPServer(("127.0.0.1", 0), server.make_handler(papers_dir, html))
    t = threading.Thread(target=httpd.handle_request, daemon=True)
    t.start()
    return httpd, t


class TestServer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.dir = d
        self.html = d / "index.html"
        self.html.write_text("<html>corpus callosum</html>", encoding="utf-8")
        papers_mod.save_paper(d / "papers", papers_mod.PaperMeta("2612.1", "T1", "A", 2026), "x" * 400)

    def tearDown(self):
        self.tmp.cleanup()

    def _open(self, path, data=None, headers=None):
        httpd, t = serve(self.dir / "papers", self.html)
        self.addCleanup(httpd.server_close)
        self.addCleanup(t.join, 5)
        if headers is None:
            headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(
            f"http://127.0.0.1:{httpd.server_port}{path}", data=data,
            headers=headers, method="POST" if data is not None else "GET")
        return urllib.request.urlopen(req)

    def test_index_serves_html(self):
        with self._open("/") as r:
            self.assertIn(b"corpus callosum", r.read())

    def test_papers_endpoint_lists_corpus(self):
        with self._open("/api/papers") as r:
            data = json.loads(r.read())
        self.assertEqual(data["papers"][0]["id"], "2612.1")
        self.assertEqual(data["stats"]["papers"], 1)

    def test_review_success_returns_report(self):
        with mock.patch("review.call_savant", return_value='{"summary": "s"}'):
            with self._open("/api/review", data=b'{"question": "q"}') as r:
                data = json.loads(r.read())
        self.assertEqual(data["report"]["summary"], "s")
        self.assertEqual(data["stats"]["papers"], 1)

    def test_review_requires_json_content_type(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._open("/api/review", data=b"{}", headers={})
        self.assertEqual(ctx.exception.code, 415)

    def test_review_rejects_non_object_body(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._open("/api/review", data=b"[]")
        self.assertEqual(ctx.exception.code, 400)

    def test_review_rejects_empty_paper_corpus(self):
        with tempfile.TemporaryDirectory() as empty:
            httpd, t = serve(Path(empty), self.html)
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
        with mock.patch("review.call_savant", side_effect=review.ReviewError("boom")):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._open("/api/review", data=b"{}")
        self.assertEqual(ctx.exception.code, 502)
        self.assertIn("boom", json.loads(ctx.exception.read())["error"])
