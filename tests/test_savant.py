# tests/test_savant.py
import unittest, json, io
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
import savant

class FakeResp:
    def __init__(self, payload): self._p = json.dumps(payload).encode()
    def read(self): return self._p
    def __enter__(self): return self
    def __exit__(self, *a): pass

class BadResp:
    def read(self): return b"<html>oops</html>"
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
    @mock.patch.object(savant, "DOTENV_PATH", Path("no-such.env"))
    def test_missing_key_raises(self):
        with self.assertRaises(savant.SavantError):
            savant.chat([{"role": "user", "content": "hi"}])

    @mock.patch.dict("os.environ", {"SUBQ_API_KEY": "k-test"})
    @mock.patch("urllib.request.urlopen")
    def test_http_error_becomes_savant_error(self, urlopen):
        urlopen.side_effect = HTTPError(
            "https://api.subq.ai/v1/chat/completions", 401, "Unauthorized", {},
            io.BytesIO(b'{"error":"bad key"}'))
        with self.assertRaises(savant.SavantError):
            savant.chat([{"role": "user", "content": "hi"}])

    @mock.patch.dict("os.environ", {"SUBQ_API_KEY": "k-test"})
    @mock.patch("urllib.request.urlopen")
    def test_non_json_response_becomes_savant_error(self, urlopen):
        urlopen.return_value = BadResp()
        with self.assertRaises(savant.SavantError):
            savant.chat([{"role": "user", "content": "hi"}])
