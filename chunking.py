"""Shared sliding-window chunker, used by both the PDF and Markdown loaders."""

from dataclasses import dataclass

CHUNK_SIZE = 1500     # characters (~300-400 tokens)
CHUNK_OVERLAP = 200   # overlap so a sentence split across chunks isn't lost


@dataclass
class Chunk:
    start: int   # character offset into the input text
    end: int
    text: str


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[Chunk]:
    """Split text into overlapping windows, preferring to break at a full stop.

    Same windowing/boundary logic as the original ingest.py's chunk_text, but
    also returns each chunk's (start, end) offset into `text` so callers that
    need to locate a chunk (e.g. which heading it falls under) can do so.
    """
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + size, n)
        if end < n:
            last_stop = text.rfind(". ", start + size // 2, end)
            if last_stop != -1:
                end = last_stop + 1
        chunks.append(Chunk(start, end, text[start:end].strip()))
        if end >= n:
            break
        start = end - overlap
    return chunks
