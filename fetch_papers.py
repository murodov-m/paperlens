"""Fetch papers from arXiv into the local corpus folder.

Usage:
  python fetch_papers.py --query '"long-context" AND cat:cs.CL' --max 15
  python fetch_papers.py --ids 2612.22714,2612.22625
"""
import argparse
import gzip
import io
import re
import tarfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import papers

NS = {"a": "http://www.w3.org/2005/Atom"}
API = "http://export.arxiv.org/api/query?"


def _entries(params: dict) -> list[dict]:
    try:
        raw = urllib.request.urlopen(API + urllib.parse.urlencode(params), timeout=120).read()
    except OSError as ex:  # URLError and friends
        print("warning: arxiv API request failed -", ex)
        return []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        print("warning: arxiv returned non-XML")
        return []
    out = []
    for e in root.findall("a:entry", NS):
        id_el = e.find("a:id", NS)
        pub_el = e.find("a:published", NS)
        title_el = e.find("a:title", NS)
        if not (id_el is not None and id_el.text and pub_el is not None and pub_el.text):
            print("warning: skipping malformed arxiv entry")
            continue
        aid = re.sub(r"v\d+$", "", id_el.text.split("/abs/", 1)[-1])
        out.append({
            "id": aid,
            "title": " ".join((title_el.text or aid).split()),
            "authors": ", ".join(
                a.find("a:name", NS).text for a in e.findall("a:author", NS)
                if a.find("a:name", NS) is not None),
            "year": int(pub_el.text[:4]),
        })
    return out


def fetch_source(aid: str) -> str:
    raw = urllib.request.urlopen(f"https://arxiv.org/e-print/{aid}", timeout=180).read()
    if raw[:4] == b"%PDF":
        raise ValueError("source is a bare PDF, no LaTeX available")
    chunks: list[tuple[str, str]] = []
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tar:
            for m in tar.getmembers():
                if m.isfile() and m.name.endswith(".tex"):
                    f = tar.extractfile(m)
                    if f:
                        chunks.append((m.name, f.read().decode("utf-8", errors="replace")))
    except tarfile.TarError:
        if raw[:2] == b"\x1f\x8b":
            chunks.append(("main", gzip.decompress(raw).decode("utf-8", errors="replace")))
        else:
            chunks.append(("main", raw.decode("utf-8", errors="replace")))
    # the file with \documentclass is the main one; keep everything (papers split sections across files)
    chunks.sort(key=lambda kv: 0 if "\\documentclass" in kv[1] else 1)
    return "\n".join(c for _, c in chunks)


def main() -> None:
    ap = argparse.ArgumentParser(description="Fetch arXiv papers into papers/")
    ap.add_argument("--query", default=None, help="arXiv search query, e.g. '\"long-context\" AND cat:cs.CL'")
    ap.add_argument("--ids", default=None, help="comma-separated arXiv ids")
    ap.add_argument("--max", type=int, default=15)
    ap.add_argument("--out", default="papers")
    args = ap.parse_args()
    if not args.query and not args.ids:
        ap.error("give --query or --ids")

    if args.ids:
        ids = [i.strip() for i in args.ids.split(",") if i.strip()]
        entries = _entries({"id_list": ",".join(ids), "max_results": len(ids)})
    else:
        entries = _entries({
            "search_query": args.query, "start": 0,
            "max_results": args.max, "sortBy": "relevance", "sortOrder": "descending",
        })

    out = Path(args.out)
    print(f"{len(entries)} papers found")
    for e in entries:
        target = out / f"{e['id'].replace('/', '_')}.txt"
        if target.exists():
            print("skip (exists):", e["id"])
            continue
        try:
            tex = fetch_source(e["id"])
        except Exception as ex:  # one bad paper must not stop the batch
            print("warning: failed", e["id"], "-", ex)
            continue
        body = papers.clean_latex(tex)
        if len(body) < 2000:
            print("warning: too little text, skipped", e["id"], len(body))
            continue
        papers.save_paper(out, papers.PaperMeta(e["id"], e["title"], e["authors"], e["year"]), body)
        print("saved", e["id"], f"{len(body):,} chars")
        time.sleep(3)  # arXiv asks for politeness

    loaded = papers.load_papers(out)
    s = papers.papers_stats(loaded)
    print(f"corpus: {s['papers']} papers, {s['chars']:,} chars, ~{s['est_tokens']:,} tokens")


if __name__ == "__main__":
    main()
