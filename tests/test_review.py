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
