"""
ingest.py - Load every configured collection into a searchable store.

Pipeline:  collections.yaml  ->  per-collection PDF/Markdown loaders
           ->  (1) chunks.jsonl   (used later for BM25 keyword search)
           ->  (2) Chroma vector DB (used for semantic search)

Collections and their folders are defined in collections.yaml. Each run
rebuilds both chunks.jsonl and the Chroma collection from scratch, so a
removed or renamed document doesn't leave stale chunks behind.

Run from the project root:
    python ingest.py
"""

import json
import random
from pathlib import Path

import chromadb
import yaml

from markdown_loader import load_markdown_collection
from pdf_loader import load_pdf_collection

COLLECTIONS_FILE = Path("collections.yaml")
CHUNKS_FILE = Path("chunks.jsonl")
CHROMA_DIR = "chroma_db"
CHROMA_COLLECTION = "chunks"

# Metadata fields copied into Chroma. Not every chunk has every field
# (e.g. markdown chunks have no "authors") - missing ones are just omitted.
CHROMA_METADATA_KEYS = (
    "collection", "doc_id", "title", "date", "source_type", "location",
    "authors", "arxiv_id", "private",
)


def load_collections_config() -> list[dict]:
    with open(COLLECTIONS_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)["collections"]


def build_all_chunks(collections_config: list[dict]) -> list[dict]:
    all_chunks = []
    for cfg in collections_config:
        name, path = cfg["name"], Path(cfg["path"])
        print(f"Collection '{name}' ({path}):")
        if not path.exists():
            print(f"  ! {path} does not exist, skipping")
            continue
        collection_chunks = []
        if list(path.glob("*.pdf")):
            collection_chunks += load_pdf_collection(path, name)
        if list(path.glob("*.md")) or list(path.glob("*.txt")):
            collection_chunks += load_markdown_collection(path, name)
        for c in collection_chunks:
            c["private"] = cfg.get("private", True)
        all_chunks += collection_chunks
    return all_chunks


def save_jsonl(chunks: list[dict], path: Path):
    with open(path, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")


def save_to_chroma(chunks: list[dict]):
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    # Rebuild from scratch each run so removed/renamed docs don't leave stale chunks.
    if CHROMA_COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(CHROMA_COLLECTION)
    # Default embedding model (all-MiniLM-L6-v2) runs locally - free.
    # First run downloads it (~80 MB).
    col = client.create_collection(CHROMA_COLLECTION, metadata={"hnsw:space": "cosine"})

    batch = 100
    for i in range(0, len(chunks), batch):
        part = chunks[i:i + batch]
        col.add(
            ids=[c["chunk_id"] for c in part],
            documents=[c["text"] for c in part],
            metadatas=[
                {k: c[k] for k in CHROMA_METADATA_KEYS if c.get(k) is not None}
                for c in part
            ],
        )
    print(f"Stored {col.count()} chunks in Chroma ({CHROMA_DIR}/)")


if __name__ == "__main__":
    collections_config = load_collections_config()

    print("Loading and chunking collections...")
    chunks = build_all_chunks(collections_config)
    if not chunks:
        raise SystemExit("No chunks produced - check collections.yaml and collection folders")

    save_jsonl(chunks, CHUNKS_FILE)
    print(f"Wrote {len(chunks)} chunks to {CHUNKS_FILE}")

    print("Embedding into Chroma (first run is slower)...")
    save_to_chroma(chunks)

    # Sanity check: eyeball a few chunks - extraction is often messier than expected
    print("\n--- 3 random chunks ---")
    for c in random.sample(chunks, min(3, len(chunks))):
        print(f"\n[{c['chunk_id']}] {c['title']} ({c.get('date')})")
        print(c["text"][:300], "...")
