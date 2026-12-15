# PaperLens: launch post + entry form copy

## X post (tag @subquadratic, #BuiltWithSavant #contest)

I fed 16 full arXiv papers (~287k tokens) to @subquadratic Savant in ONE request and asked for a literature review. It came back with 9 themes, 9 open questions, and 2 direct conflicts between papers, each with verbatim quotes and paper ids.

No chunking. No RAG. No vector DB.

#BuiltWithSavant #contest

## Short description (form, max 500 chars)

PaperLens is a document-intelligence tool for research corpora: it fetches full papers from arXiv (LaTeX source, not PDF scraps), sends every complete paper to SubQ Savant in a single high-reasoning request, and renders a structured literature review: themes, conflicting findings with verbatim quotes and paper/section references, research gaps, methodological patterns, central papers, and future directions. Because the whole corpus sits in one context, it finds conflicts and connections across papers that retrieval cannot: the conflicting passages share no keywords, so nothing can be fetched until everything has been read.

## Demo

Screenshot or 30s screen recording of http://127.0.0.1:8000 after clicking "Review corpus" on the 16-paper corpus.
