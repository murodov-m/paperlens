# Corpus Callosum

Cross-document insight from research papers, in one long context.

Point it at a corpus of full research papers (fetched from arXiv as LaTeX source). It sends **every paper to SubQ Savant in one request** and renders a structured literature review: themes, conflicting findings with verbatim quotes, research gaps, methodological patterns, central papers and future directions.

## Why long context matters here

Cross-paper conflicts and themes emerge only when the model reads whole papers side by side. A RAG pipeline retrieves chunks that look similar to the question, but the interesting conflict is often between a method in Paper A's Section 4 and a result in Paper B's Table 2, which share no keywords. Retrieval can't choose what to fetch before the conflict is known. Savant reads everything at once: no chunks, no vector database, no retrieval.

## Quickstart

```bash
# 1. your key
cp .env.example .env   # then put your SubQ API key in .env

# 2. fetch a corpus (arXiv, LaTeX source -> clean text with [SECTION] markers)
python fetch_papers.py --query '"long-context" AND cat:cs.CL' --max 15
# or by id:
python fetch_papers.py --ids 2612.22714,2612.22625

# 3. run
python server.py --port 8000
# open http://127.0.0.1:8000
```

No dependencies beyond Python 3.10+. Paper texts live in `papers/` as plain text with a metadata header and are never committed; the fetch command reproduces them.

## Demo

The demo corpus is 16 cs.CL papers (~1.15M chars, ~287k tokens) sent in one high-reasoning request to `subq-savant-1.4` (4M-token context). The output is committed at `docs/demo-report.json`: 9 themes, 2 cross-paper conflicts, 9 open questions, 7 central papers, every citation a real paper id from the corpus.

## Tests

```bash
python -m unittest discover -s tests -t .
```

## Built with SubQ Savant

The app calls `subq-savant-1.4` through the SubQ API (OpenAI-compatible, `https://api.subq.ai/v1`). The whole corpus goes out as one Chat Completions request asking for strict JSON; the server parses and validates it and the UI renders the report.
