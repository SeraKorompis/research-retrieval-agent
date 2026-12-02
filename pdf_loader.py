"""Load a collection directory of PDFs (with optional refs.bib metadata) into chunks.

PDF filename == BibTeX key == doc_id, e.g. collections/papers/smith2021.pdf
matches a `@article{smith2021, ...}` entry in collections/papers/refs.bib.
A PDF without a matching entry still gets ingested, using the filename as its
title - this is what lets you drop a PDF in and add its refs.bib entry later.
"""

import re
from pathlib import Path

import bibtexparser
import pymupdf

from chunking import chunk_text


def load_bibtex(bib_path: Path) -> dict:
    """Return {bibtex_key: {title, authors, date, arxiv_id}}."""
    if not bib_path.exists():
        print(f"  no {bib_path} - PDF metadata will come from filenames only")
        return {}

    library = bibtexparser.parse_file(str(bib_path))
    meta = {}
    for entry in library.entries:
        fields = {k.lower(): str(v.value) for k, v in entry.fields_dict.items()}
        year = fields.get("year", "").strip()
        meta[entry.key] = {
            "title": clean_bib(fields.get("title", entry.key)),
            "authors": clean_bib(fields.get("author", "Unknown")),
            "date": year or None,
            "arxiv_id": fields.get("eprint") or None,
        }
    return meta


def clean_bib(s: str) -> str:
    """Remove BibTeX braces and squash whitespace."""
    return re.sub(r"\s+", " ", s.replace("{", "").replace("}", "")).strip()


def clean_text(text: str) -> str:
    text = re.sub(r"-\n(\w)", r"\1", text)   # re-join words hyphenated across lines
    text = re.sub(r"\s+", " ", text)          # collapse newlines/spaces
    return text.strip()


REFERENCES_HEADING_RE = re.compile(r"^(references|bibliography)\s*[:.]?$", re.IGNORECASE)


def extract_pages(pdf_path: Path) -> tuple[list[tuple[int, str]], int]:
    """Return ([(page_number, text), ...], pages_skipped) with 1-based page numbers.

    Stops at the first page containing a standalone "References" or
    "Bibliography" line. Text before that heading on the same page is kept;
    everything from there on (including later pages) is dropped as back matter.
    """
    pages = []
    with pymupdf.open(pdf_path) as doc:
        total_pages = doc.page_count
        last_kept_page = total_pages
        for i, page in enumerate(doc, start=1):
            lines = page.get_text().splitlines()
            cutoff_idx = next(
                (idx for idx, line in enumerate(lines)
                 if REFERENCES_HEADING_RE.match(line.strip())),
                None,
            )
            if cutoff_idx is not None:
                text = clean_text("\n".join(lines[:cutoff_idx]))
                if len(text) > 50:
                    pages.append((i, text))
                    last_kept_page = i
                else:
                    last_kept_page = i - 1
                break

            text = clean_text("\n".join(lines))
            if len(text) > 50:               # skip blank/figure-only pages
                pages.append((i, text))
            last_kept_page = i

    return pages, total_pages - last_kept_page


def load_pdf_collection(collection_dir: Path, collection: str) -> list[dict]:
    bib_meta = load_bibtex(collection_dir / "refs.bib")
    chunks = []

    for pdf in sorted(collection_dir.glob("*.pdf")):
        doc_id = pdf.stem
        info = bib_meta.get(doc_id)
        if info is None:
            print(f"  ! {pdf.name}: no BibTeX entry with key '{doc_id}', using filename")
            info = {"title": doc_id, "authors": "Unknown", "date": None, "arxiv_id": None}

        n_before = len(chunks)
        pages, pages_skipped = extract_pages(pdf)
        for page_num, page_text in pages:
            location = f"p{page_num}"
            for idx, c in enumerate(chunk_text(page_text)):
                chunks.append({
                    "chunk_id": f"{collection}/{doc_id}/{location}/{idx}",
                    "collection": collection,
                    "doc_id": doc_id,
                    "title": info["title"],
                    "date": info["date"],
                    "source_type": "pdf",
                    "location": location,
                    "text": c.text,
                    "authors": info["authors"],
                    "arxiv_id": info["arxiv_id"],
                })
        skipped_note = f" ({pages_skipped} pages skipped: references)" if pages_skipped else ""
        print(f"  {pdf.name}: {len(chunks) - n_before} chunks{skipped_note}")

    return chunks
