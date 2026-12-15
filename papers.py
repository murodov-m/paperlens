"""Research paper corpus: arXiv fetch, LaTeX cleanup, save/load."""
import re

_COMMENT = re.compile(r"(?<!\\)%.*")
_PREAMBLE = re.compile(
    r"^\\(?:documentclass|usepackage|newcommand|renewcommand|def|title|author|date|"
    r"maketitle|bibliographystyle|bibliography)\b.*$",
    re.MULTILINE,
)
_SECTION = re.compile(r"\\(?:sub)*section\*?\{([^{}]*)\}")
_CITE = re.compile(r"\\cite[a-zA-Z]*\{[^{}]*\}")
_REF = re.compile(r"\\(?:ref|eqref|label|includegraphics)\{[^{}]*\}")
_URL = re.compile(r"\\url\{([^{}]*)\}")
_FMT = re.compile(r"\\(?:textbf|textit|emph|texttt|textsc|textrm|underline|mathrm|mathbf)\{([^{}]*)\}")
_BEGIN_END = re.compile(r"\\(?:begin|end)\{[^{}]*\}")
_CMD_WITH_ARG = re.compile(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?\{([^{}]*)\}")
_CMD_BARE = re.compile(r"\\[a-zA-Z]+\*?")
_BLANK = re.compile(r"\n{3,}")


def clean_latex(tex: str) -> str:
    """Turn raw LaTeX into readable plain text with [SECTION: ...] markers."""
    tex = _COMMENT.sub("", tex)
    tex = _PREAMBLE.sub("", tex)
    tex = _SECTION.sub(lambda m: f"\n[SECTION: {m.group(1).strip()}]\n", tex)
    tex = _CITE.sub("", tex)
    tex = _REF.sub("", tex)
    tex = _URL.sub(lambda m: m.group(1), tex)
    tex = _FMT.sub(lambda m: m.group(1), tex)
    tex = _BEGIN_END.sub("", tex)
    for _ in range(3):  # keep braced argument text, drop the command names
        tex = _CMD_WITH_ARG.sub(lambda m: " " + m.group(1) + " ", tex)
    tex = _CMD_BARE.sub("", tex)
    tex = tex.replace("{", "").replace("}", "")
    tex = _BLANK.sub("\n\n", tex)
    return tex.strip()
