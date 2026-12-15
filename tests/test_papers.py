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
