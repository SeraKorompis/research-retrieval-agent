# NOTES

## What's built

- `collections.yaml` - named collections (path, private flag)
- `chunking.py` - shared sliding-window chunker (1500 chars / 200 overlap), prefers sentence boundaries, returns character offsets
- `pdf_loader.py` - PDF loader via PyMuPDF; metadata from `refs.bib` (BibTeX key == PDF filename == doc_id); stops ingesting a paper at a standalone "References"/"Bibliography" line
- `markdown_loader.py` - Markdown/txt loader; metadata from YAML front matter or filename; location is the heading path (e.g. "Results > Experiment 2"), not a line number
- `ingest.py` - orchestrator; rebuilds `chunks.jsonl` and the Chroma collection from scratch on every run
- `download_papers.py` - fetches arXiv papers and generates matching `refs.bib` entries (3s delay between API calls, per-paper error handling so one bad ID doesn't abort the batch)

## What's working

- Pipeline verified end-to-end on 2 placeholder arXiv papers (Attention Is All You Need, RAG for Knowledge-Intensive NLP) - 101 chunks before the references-cutoff fix, 64 after it started excluding reference-list pages
- Markdown loader verified on a hand-written test note (front matter + nested headings)
- Those 2 placeholder papers and their `refs.bib` entries have since been removed
- `collections/papers/` is currently empty, waiting for real thesis-area papers

## Next steps

1. Add 8-10 arXiv papers from thesis area (audio compression / bioacoustics) and re-run ingest
2. `tools.py`: `list_sources`, `search` (hybrid BM25 + Chroma with RRF, filterable by collection/doc_id), `read_chunk`
3. `test_search.py`: compare BM25-only vs Chroma-only vs hybrid on 5 queries
4. Agent: LangGraph with custom nodes (agent, tools, routing) - written by hand, plus the system prompt
5. Optional: a minimal hand-written loop, for comparison
6. Evaluation: 10 questions with expected answers and sources
7. README: architecture, design decisions, results, limitations
8. Optional extras: `get_references` tool, privacy routing (private collections -> local model)
