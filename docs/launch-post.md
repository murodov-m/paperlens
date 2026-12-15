# Launch post + entry form copy

## X post - Research Corpus Reviewer (the bigger entry)

I fed 16 full arXiv papers (~287k tokens) to @subquadratic Savant in ONE request and asked for a literature review. It came back with 9 themes, 9 open questions, and 2 direct conflicts between papers, each with verbatim quotes and paper ids.

No chunking. No RAG. No vector DB.

#BuiltWithSavant #contest

## Short description - Research Corpus Reviewer (form, max 500 chars)

A document-intelligence tool for research corpora: it fetches full papers from arXiv (LaTeX source, not PDF scraps), sends every complete paper to SubQ Savant in a single high-reasoning request, and renders a structured literature review: themes, conflicting findings with verbatim quotes and paper/section references, research gaps, methodological patterns, central papers, and future directions. Because the whole corpus is in one context, it finds conflicts and connections across papers that retrieval cannot: the conflicting passages share no keywords, so nothing can be fetched until everything has been read.

## X post - Contradiction Finder

I pointed @subquadratic Savant at an entire news corpus in ONE request: every article in context at once, and it caught all four planted contradictions: death toll 12 vs 14, two different collapse dates, even the mayor's name spelled two ways.

No chunking. No RAG.

#BuiltWithSavant #contest

## Short description (form, max 500 chars)

Contradiction Finder sends an entire news corpus to SubQ Savant in a single request and surfaces every place two articles disagree on hard facts (numbers, names, dates), with verbatim quotes side by side and severity ranking. It exists because cross-checking a corpus against itself is impossible with retrieval: you cannot search for a contradiction before knowing it exists, and conflicting articles often share no keywords. Demo corpus: 8 articles, 4 planted contradictions, all found.

## Demo
Screenshot or 30s screen recording of http://127.0.0.1:8000 after clicking "Find contradictions".
