import unittest
import papers

class TestCleanLatex(unittest.TestCase):
    def test_strips_comments_but_not_escaped_percent(self):
        out = papers.clean_latex("Rate 50\\% good % this is a comment\nnext line")
        self.assertIn("50\\% good", out)
        self.assertNotIn("this is a comment", out)

    def test_section_becomes_marker(self):
        out = papers.clean_latex("\\section{Methods}\nWe ran 3 seeds.")
        self.assertIn("[SECTION: Methods]", out)
        self.assertIn("We ran 3 seeds.", out)

    def test_unwraps_common_macros(self):
        out = papers.clean_latex("\\textbf{bold} \\emph{ital} \\citep{key} \\url{http://x.y}")
        self.assertIn("bold", out)
        self.assertIn("ital", out)
        self.assertNotIn("\\citep", out)
        self.assertIn("http://x.y", out)

    def test_never_crashes_on_garbage(self):
        out = papers.clean_latex("\\begin{itemize}\n\\item one\n\\end{itemize}\n$$ x_1^2 $$\n\\unknown{a}{b}")
        self.assertIsInstance(out, str)


from pathlib import Path
import tempfile

class TestCorpus(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            meta = papers.PaperMeta("2612.22714", "A Title", "A. Author, B. Author", 2026)
            papers.save_paper(Path(d), meta, "[SECTION: Intro]\nHello world.")
            loaded = papers.load_papers(Path(d))
            self.assertEqual(loaded[0].meta.arxiv_id, "2612.22714")
            self.assertEqual(loaded[0].meta.title, "A Title")
            self.assertIn("Hello world.", loaded[0].text)

    def test_stats(self):
        with tempfile.TemporaryDirectory() as d:
            papers.save_paper(Path(d), papers.PaperMeta("1", "T", "A", 2026), "x" * 400)
            stats = papers.papers_stats(papers.load_papers(Path(d)))
            self.assertEqual(stats["papers"], 1)
            self.assertEqual(stats["est_tokens"], stats["chars"] // 4)
