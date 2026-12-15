import unittest
from unittest import mock
import fetch_papers

ATOM = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2612.00001v1</id>
    <title>A  Good   Title</title>
    <published>2026-12-01T00:00:00Z</published>
    <author><name>A. Author</name></author>
  </entry>
  <entry>
    <id>http://arxiv.org/api/errors#incorrect_id_format_for_bogus</id>
    <title>Error</title>
    <summary>incorrect id format for bogus</summary>
  </entry>
</feed>"""


class FakeResp:
    def read(self): return ATOM
    def __enter__(self): return self
    def __exit__(self, *a): pass


class TestEntries(unittest.TestCase):
    @mock.patch("urllib.request.urlopen")
    def test_skips_error_entries_and_keeps_good_ones(self, urlopen):
        urlopen.return_value = FakeResp()
        out = fetch_papers._entries({"id_list": "2612.00001,bogus"})
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["id"], "2612.00001")
        self.assertEqual(out[0]["title"], "A Good Title")
        self.assertEqual(out[0]["year"], 2026)

    @mock.patch("urllib.request.urlopen")
    def test_network_error_returns_empty_with_warning(self, urlopen):
        urlopen.side_effect = OSError("boom")
        out = fetch_papers._entries({"id_list": "x"})
        self.assertEqual(out, [])
