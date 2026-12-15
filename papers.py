"""Research paper corpus: arXiv fetch, LaTeX cleanup, save/load."""
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PaperMeta:
    arxiv_id: str
    title: str
    authors: str
    year: int


@dataclass
class Paper:
    meta: PaperMeta
    text: str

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


def _safe_name(arxiv_id: str) -> str:
    return arxiv_id.replace("/", "_")


def save_paper(directory: Path, meta: PaperMeta, body: str) -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{_safe_name(meta.arxiv_id)}.txt"
    header = (
        f"# ARXIV: {meta.arxiv_id}\n# TITLE: {meta.title}\n"
        f"# AUTHORS: {meta.authors}\n# YEAR: {meta.year}\n"
    )
    path.write_text(header + body, encoding="utf-8")
    return path


def load_papers(directory: Path) -> list[Paper]:
    directory = Path(directory)
    if not directory.is_dir():
        return []
    out = []
    for path in sorted(directory.glob("*.txt")):
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        fields: dict[str, str] = {}
        body_start = 0
        for i, line in enumerate(lines):
            if line.startswith("# ") and ":" in line:
                key, _, value = line[2:].partition(":")
                fields[key.strip()] = value.strip()
                body_start = i + 1
            else:
                break
        try:
            year = int(fields.get("YEAR", "0"))
        except ValueError:
            year = 0
        meta = PaperMeta(
            arxiv_id=fields.get("ARXIV", path.stem),
            title=fields.get("TITLE", path.stem),
            authors=fields.get("AUTHORS", ""),
            year=year,
        )
        out.append(Paper(meta=meta, text="\n".join(lines[body_start:])))
    return out


def papers_stats(papers_list: list[Paper]) -> dict:
    chars = sum(len(p.text) for p in papers_list)
    return {"papers": len(papers_list), "chars": chars, "est_tokens": chars // 4}
