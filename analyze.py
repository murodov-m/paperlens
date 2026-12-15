"""Build the single mega-prompt and parse Savant's contradiction JSON."""
import json
import re

from corpus import Article


class AnalyzeError(Exception):
    pass


_SYSTEM = """You are an expert cross-document fact-checker.

You will receive a set of news articles, each in a block like:
=== ARTICLE <id> ===
TITLE: <title>
<full article text>

Find CONTRADICTIONS between articles: places where two or more articles state incompatible things as fact.

Rules:
- Only compare HARD FACTS: numbers, counts, names, dates, places, direct quotes, attributed statements.
- Ignore differences in tone, opinion, framing, emphasis, or level of detail.
- Quote VERBATIM from the article text for each side. Never paraphrase a quote.
- A contradiction needs at least two sides from different articles.
- severity: "high" for direct factual conflicts on the same quantity/name/date (e.g. 12 dead vs 14 dead), "medium" for clear but less central conflicts, "low" for suspicious inconsistencies that may be explained by context.

Return ONLY JSON, no prose, exactly this shape:
{"contradictions": [{"claim": "<what is in dispute>", "severity": "high|medium|low", "sides": [{"article_id": "<id>", "quote": "<verbatim quote>"}, ...]}]}

If there are no contradictions return {"contradictions": []}."""


def build_messages(articles: list[Article]) -> list[dict]:
    blocks = [
        f"=== ARTICLE {a.id} ===\nTITLE: {a.title}\n{a.text}" for a in articles
    ]
    user = (
        f"Compare these {len(articles)} articles and find contradictions.\n\n"
        + "\n\n".join(blocks)
    )
    return [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": user},
    ]


_FENCE_START = re.compile(r"^```(?:json)?\s*", re.IGNORECASE)
_FENCE_END = re.compile(r"\s*```$")


def parse_contradictions(raw: str) -> list[dict]:
    text = _FENCE_END.sub("", _FENCE_START.sub("", raw.strip()))
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise AnalyzeError(f"Savant did not return valid JSON: {e}") from e
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        items = data.get("contradictions")
    else:
        items = None
    if not isinstance(items, list):
        raise AnalyzeError("Savant JSON has no 'contradictions' list")
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        claim = str(item.get("claim", "")).strip()
        severity = item.get("severity", "medium")
        if severity not in ("high", "medium", "low"):
            severity = "medium"
        sides = []
        for side in item.get("sides") or []:
            if isinstance(side, dict) and side.get("article_id") and side.get("quote"):
                sides.append(
                    {"article_id": str(side["article_id"]), "quote": str(side["quote"])}
                )
        if claim and len(sides) >= 2:
            out.append({"claim": claim, "severity": severity, "sides": sides})
    return out
