"""Build the single mega-prompt for a research corpus and parse Savant's report."""
import hashlib
import json
import re
from pathlib import Path

import savant
from papers import Paper

CACHE_DIR = Path(".superpowers/cache")


class ReviewError(Exception):
    pass


_SYSTEM = """You are an expert research synthesizer.

You receive a corpus of research papers, each in a block like:
=== PAPER <arxiv_id> ===
TITLE: <title>
AUTHORS: <authors>
YEAR: <year>
<full paper text, with [SECTION: <name>] markers where the original had sections>

Analyze the WHOLE corpus together. Rules:
- Cite ONLY papers that appear in the corpus, by their exact arxiv_id.
- Quotes must be VERBATIM from the paper text. Never paraphrase inside a quote.
- A conflict needs at least two sides from DIFFERENT papers, stating incompatible things.
- Prefer insights that require seeing many papers at once: direct conflicts between papers, themes that emerge across 20+ papers, gaps nobody addresses.
- Do not invent paper ids, section names, numbers or findings.

Return ONLY JSON, exactly this shape:
{"summary": "executive summary of the corpus",
 "themes": [{"name": "...", "description": "...", "papers": ["<id>", ...]}],
 "conflicts": [{"claim": "<what is in dispute>", "sides": [{"paper_id": "<id>", "section": "<section name or empty>", "quote": "<verbatim>"}, ...]}],
 "gaps": [{"question": "...", "why": "...", "papers": ["<id>", ...]}],
 "methods": ["methodological patterns and limitations", ...],
 "central_papers": [{"paper_id": "<id>", "why": "..."}],
 "future_directions": ["..."]}"""


def build_messages(papers: list[Paper], question: str) -> list[dict]:
    blocks = []
    for p in papers:
        m = p.meta
        blocks.append(
            f"=== PAPER {m.arxiv_id} ===\nTITLE: {m.title}\nAUTHORS: {m.authors}\n"
            f"YEAR: {m.year}\n{p.text}"
        )
    user = (
        f"Research question: {question}\n\n"
        f"The corpus has {len(papers)} papers.\n\n" + "\n\n".join(blocks)
    )
    return [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": user},
    ]


def call_savant(papers: list[Paper], question: str, use_cache: bool = True) -> str:
    messages = build_messages(papers, question)
    config = {"messages": messages, "model": savant.MODEL, "reasoning_effort": "high", "max_tokens": 16000}
    key = hashlib.sha256(json.dumps(config).encode("utf-8")).hexdigest()[:16]
    cache_file = CACHE_DIR / f"{key}.json"
    if use_cache and cache_file.is_file():
        return json.loads(cache_file.read_text(encoding="utf-8"))["raw"]
    raw = savant.chat(messages, reasoning_effort="high", max_tokens=16000)
    try:
        parse_report(raw)  # never cache a reply we can't use
    except ReviewError:
        return raw
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(
        json.dumps({"question": question, "papers": [p.meta.arxiv_id for p in papers], "raw": raw}),
        encoding="utf-8",
    )
    return raw


_FENCE_START = re.compile(r"^```(?:json)?\s*", re.IGNORECASE)
_FENCE_END = re.compile(r"\s*```$")


def _str_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v) for v in value if isinstance(v, (str, int, float))]


def _id_list(value) -> list[str]:
    return _str_list(value)


def parse_report(raw: str) -> dict:
    text = _FENCE_END.sub("", _FENCE_START.sub("", raw.strip()))
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ReviewError(f"Savant did not return valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise ReviewError("Savant JSON is not an object")

    conflicts = []
    for item in data.get("conflicts") or []:
        if not isinstance(item, dict):
            continue
        claim = str(item.get("claim", "")).strip()
        sides = []
        seen = set()
        for side in item.get("sides") or []:
            if not isinstance(side, dict):
                continue
            pid, quote = side.get("paper_id"), side.get("quote")
            if pid and quote and str(pid) not in seen:
                seen.add(str(pid))
                sides.append({"paper_id": str(pid), "section": str(side.get("section", "")), "quote": str(quote)})
        if claim and len(sides) >= 2:
            conflicts.append({"claim": claim, "sides": sides})

    themes = []
    for item in data.get("themes") or []:
        if isinstance(item, dict) and item.get("name"):
            themes.append({
                "name": str(item["name"]),
                "description": str(item.get("description", "")),
                "papers": _id_list(item.get("papers")),
            })

    gaps = []
    for item in data.get("gaps") or []:
        if isinstance(item, dict) and item.get("question"):
            gaps.append({
                "question": str(item["question"]),
                "why": str(item.get("why", "")),
                "papers": _id_list(item.get("papers")),
            })

    central = []
    for item in data.get("central_papers") or []:
        if isinstance(item, dict) and item.get("paper_id"):
            central.append({"paper_id": str(item["paper_id"]), "why": str(item.get("why", ""))})

    return {
        "summary": str(data.get("summary", "")),
        "themes": themes,
        "conflicts": conflicts,
        "gaps": gaps,
        "methods": _str_list(data.get("methods")),
        "central_papers": central,
        "future_directions": _str_list(data.get("future_directions")),
    }
