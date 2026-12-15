# Contradiction Finder & Research Corpus Reviewer

Two long-context tools in one repo, both built on SubQ Savant:

- **Contradiction Finder** (`/`): finds conflicts across a news corpus.
- **Research Corpus Reviewer** (`/review`): turns a pile of full research papers into a structured literature review: themes, conflicts with quotes, gaps, methods, central papers, future directions.

# Contradiction Finder

Point it at a pile of news articles. It sends the **entire corpus to SubQ Savant in one request** and shows every place two articles disagree on hard facts: numbers, names, dates, places. Quotes side by side, severity ranked.

## Why this needs long context

Deciding which two of a thousand articles contradict each other means reading all of them. Retrieval can't help: you can't search for a contradiction before you know it exists, and the conflicting pair often shares no keywords. The only honest way to cross-check a corpus against itself is to hold the whole thing in context at once. That's what Savant is for: up to 4M tokens in a single request.

## Quickstart

```bash
# 1. put your key in .env (see .env.example)
cp .env.example .env   # then edit .env

# 2. run
python server.py --port 8000

# 3. open http://127.0.0.1:8000
```

No dependencies beyond Python 3.10+. Put articles in `corpus/` as `.txt`, `.md` (first non-empty line becomes the title) or `.json` (`{"title": ..., "text": ...}`). Click **Find contradictions**.

## Built with SubQ Savant

The app calls `subq-savant-1.4` through the SubQ API (OpenAI-compatible, `https://api.subq.ai/v1`). The whole corpus goes out as one Chat Completions request asking for strict JSON; the server parses and validates it and the UI renders the result.

## Demo corpus

`corpus/` ships eight short fictional news articles about a tunnel collapse in Aurora Bay, with four deliberately planted contradictions (death toll, tunnel length, collapse date, mayor's name). Savant finds all four and nothing else.

## Research Corpus Reviewer

```bash
# fetch papers (arXiv, LaTeX source -> clean text)
python fetch_papers.py --query '"long-context" AND cat:cs.CL' --max 15
# or: python fetch_papers.py --ids 2612.22714,2612.22625

# open http://127.0.0.1:8000/review and click Review corpus
```

Every full paper goes into ONE SubQ Savant request (high reasoning). The demo corpus is 16 cs.CL papers, ~1.15M chars, ~287k tokens, and the review output is committed at `docs/demo-report.json`. Paper full texts are never committed; the fetch command reproduces them.

**Why long context matters here:** cross-paper conflicts and themes emerge only when the model reads whole papers side by side. A RAG pipeline retrieves chunks that look similar to the question, but the interesting conflict is between a method in Paper A's Section 4 and a result in Paper B's Table 2, which share no keywords. Retrieval can't choose what to fetch before the conflict is known; Savant reads everything at once. No chunks, no vector database, no retrieval.

## Tests

```bash
python -m unittest discover tests -v
```
