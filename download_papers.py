"""
download_papers.py - Fetch arXiv papers into a collection and record them in refs.bib.

For each arXiv ID not already recorded:
    1. fetch title/authors/year from the arXiv API
    2. generate a BibTeX key as firstauthor+year (e.g. smith2021), with
       a/b/c... suffixes on collision
    3. download the PDF as <key>.pdf (PDF filename == BibTeX key == doc_id)
    4. append a matching entry to refs.bib

PDFs are never committed (see .gitignore) - this script is what regenerates
the corpus. refs.bib entries you add by hand for manually-dropped-in PDFs
are preserved; this script only appends, never overwrites existing entries.

Waits 3s between arXiv API requests, per arXiv's usage guidelines.

Usage:
    python download_papers.py 2301.12345 2310.06825
    python download_papers.py --collection papers 2301.12345
"""

import argparse
import re
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import bibtexparser
import yaml
from bibtexparser.model import Entry, Field

COLLECTIONS_FILE = Path("collections.yaml")
ATOM_NS = "{http://www.w3.org/2005/Atom}"
REQUEST_DELAY_SECONDS = 3


def resolve_collection_dir(name: str) -> Path:
    with open(COLLECTIONS_FILE, encoding="utf-8") as f:
        collections = yaml.safe_load(f)["collections"]
    for cfg in collections:
        if cfg["name"] == name:
            return Path(cfg["path"])
    raise SystemExit(f"No collection named '{name}' in {COLLECTIONS_FILE}")


def fetch_arxiv_metadata(arxiv_id: str) -> dict:
    url = f"https://export.arxiv.org/api/query?id_list={arxiv_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "research-retrieval-agent/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        root = ET.fromstring(resp.read())

    entry = root.find(f"{ATOM_NS}entry")
    if entry is None:
        raise ValueError(f"arXiv API returned no entry for id '{arxiv_id}'")

    title = re.sub(r"\s+", " ", entry.find(f"{ATOM_NS}title").text).strip()
    authors = [a.find(f"{ATOM_NS}name").text.strip() for a in entry.findall(f"{ATOM_NS}author")]
    year = entry.find(f"{ATOM_NS}published").text[:4]

    pdf_url = None
    for link in entry.findall(f"{ATOM_NS}link"):
        if link.get("title") == "pdf":
            pdf_url = link.get("href")
            break
    if pdf_url is None:
        pdf_url = f"https://arxiv.org/pdf/{arxiv_id}"

    return {"title": title, "authors": authors, "year": year, "pdf_url": pdf_url}


def download_pdf(url: str, dest: Path):
    req = urllib.request.Request(url, headers={"User-Agent": "research-retrieval-agent/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())


def make_key(first_author: str, year: str, existing_keys: set) -> str:
    surname = first_author.split()[-1]
    surname = unicodedata.normalize("NFKD", surname).encode("ascii", "ignore").decode("ascii")
    surname = re.sub(r"[^a-z]", "", surname.lower())
    base = f"{surname}{year}"
    if base not in existing_keys:
        return base
    for suffix in "abcdefghijklmnopqrstuvwxyz":
        if base + suffix not in existing_keys:
            return base + suffix
    raise RuntimeError(f"too many BibTeX key collisions for '{base}'")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arxiv_ids", nargs="+", help="arXiv IDs, e.g. 2301.12345")
    parser.add_argument("--collection", default="papers", help="collection name from collections.yaml")
    args = parser.parse_args()

    collection_dir = resolve_collection_dir(args.collection)
    collection_dir.mkdir(parents=True, exist_ok=True)
    bib_path = collection_dir / "refs.bib"

    library = bibtexparser.parse_file(str(bib_path)) if bib_path.exists() else bibtexparser.Library()
    existing_keys = {e.key for e in library.entries}
    existing_arxiv_ids = {
        str(e.fields_dict["eprint"].value) for e in library.entries if "eprint" in e.fields_dict
    }

    new_entries = 0
    attempted = 0
    failed_ids = []
    for arxiv_id in args.arxiv_ids:
        arxiv_id = arxiv_id.strip()
        if arxiv_id in existing_arxiv_ids:
            print(f"  skip {arxiv_id}: already in {bib_path}")
            continue

        if attempted > 0:
            time.sleep(REQUEST_DELAY_SECONDS)  # be polite to the arXiv API
        attempted += 1

        try:
            print(f"  fetching {arxiv_id} ...")
            meta = fetch_arxiv_metadata(arxiv_id)
            key = make_key(meta["authors"][0], meta["year"], existing_keys)
            download_pdf(meta["pdf_url"], collection_dir / f"{key}.pdf")
        except Exception as e:
            print(f"  ! {arxiv_id} failed: {e}")
            failed_ids.append(arxiv_id)
            continue

        existing_keys.add(key)
        library.add(Entry(
            entry_type="article",
            key=key,
            fields=[
                Field("title", meta["title"]),
                Field("author", " and ".join(meta["authors"])),
                Field("year", meta["year"]),
                Field("eprint", arxiv_id),
                Field("archiveprefix", "arXiv"),
            ],
        ))
        new_entries += 1
        print(f"  {arxiv_id} -> {key}.pdf")

    if new_entries:
        bibtexparser.write_file(str(bib_path), library)
        print(f"Added {new_entries} entries to {bib_path}")
    else:
        print("No new papers to add.")

    if failed_ids:
        print(f"Failed: {', '.join(failed_ids)}")


if __name__ == "__main__":
    main()
