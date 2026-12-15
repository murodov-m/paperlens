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

    def test_duplicate_stems_get_unique_ids(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.txt").write_text("T\none", encoding="utf-8")
            (Path(d) / "a.md").write_text("T\ntwo", encoding="utf-8")
            ids = [a.id for a in load_corpus(Path(d))]
            self.assertEqual(len(ids), 2)
            self.assertEqual(len(ids), len(set(ids)))

    def test_malformed_json_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "bad.json").write_text("{not json", encoding="utf-8")
            (Path(d) / "ok.txt").write_text("T\nfine", encoding="utf-8")
            arts = load_corpus(Path(d))
            self.assertEqual([a.id for a in arts], ["ok"])
