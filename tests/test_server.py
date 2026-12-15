# tests/test_server.py
import tempfile, unittest, threading, json, urllib.request, urllib.error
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

    def test_analyze_rejects_empty_corpus(self):
        with tempfile.TemporaryDirectory() as d:
            html = Path(d) / "ui.html"; html.write_text("<html></html>", encoding="utf-8")
            httpd = HTTPServer(("127.0.0.1", 0), server.make_handler(Path(d), html))
            t = threading.Thread(target=httpd.handle_request); t.start()
            req = urllib.request.Request(
                f"http://127.0.0.1:{httpd.server_port}/api/analyze",
                data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req)
            self.assertEqual(ctx.exception.code, 400)
            body = json.loads(ctx.exception.read())
            self.assertIn("empty", body["error"])
            httpd.server_close(); t.join()
