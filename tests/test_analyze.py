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

    def test_preserves_unicode_newlines_and_quotes(self):
        raw = '{"contradictions": [{"claim": "m\\u00e8tre", "severity": "high", "sides": [{"article_id": "a", "quote": "ligne 1\\n\\u00ab 12 morts \\u00bb"}, {"article_id": "b", "quote": "ligne 1\\n\\u00ab 14 morts \\u00bb"}]}]}'
        out = analyze.parse_contradictions(raw)
        self.assertEqual(out[0]["claim"], "mètre")
        self.assertIn("\n", out[0]["sides"][0]["quote"])
        self.assertIn("« 12 morts »", out[0]["sides"][0]["quote"])
