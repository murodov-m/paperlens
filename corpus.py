"""Load a news corpus from a directory of article files."""
import json
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Article:
    id: str
    title: str
    text: str


_SUPPORTED = {".txt", ".md", ".json"}


def _load_one(path: Path) -> Article:
    raw = path.read_text(encoding="utf-8", errors="replace")
    article_id = path.stem
    if path.suffix == ".json":
        data = json.loads(raw)
        title = str(data.get("title", article_id))
        text = str(data.get("text", ""))
    else:
        lines = raw.splitlines()
        title = ""
        for line in lines:
            if line.strip():
                title = line.strip()
                break
        text = raw
    return Article(id=article_id, title=title, text=text)


def load_corpus(directory: Path) -> list[Article]:
    directory = Path(directory)
    if not directory.is_dir():
        return []
    articles = []
    used: set[str] = set()
    for path in sorted(directory.iterdir()):
        if path.is_file() and path.suffix.lower() in _SUPPORTED:
            try:
                article = _load_one(path)
            except (json.JSONDecodeError, OSError, UnicodeError) as e:
                print(f"warning: skipping {path.name}: {e}", file=sys.stderr)
                continue
            base, n = article.id, 1
            while article.id in used:
                n += 1
                article.id = f"{base}-{n}"
            used.add(article.id)
            articles.append(article)
    return articles


def corpus_stats(articles: list[Article]) -> dict:
    chars = sum(len(a.text) for a in articles)
    return {"articles": len(articles), "chars": chars, "est_tokens": chars // 4}
