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

## Tests

```bash
python -m unittest discover tests -v
```
