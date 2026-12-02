"""Load a collection directory of Markdown/txt notes into chunks.

Metadata comes from YAML front matter if present, otherwise falls back to the
filename (date pattern `2026-03-14.md`) or the first heading. `location` is
the heading path a chunk falls under, e.g. "Results > Experiment 2" - not a
line number - so it still makes sense if the file is edited later.
"""

import re
from pathlib import Path

import yaml

from chunking import chunk_text

FRONT_MATTER_RE = re.compile(r"^---\s*\n(.*?\n)---\s*\n", re.DOTALL)
HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.+?)\s*$", re.MULTILINE)
DATE_IN_FILENAME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def split_front_matter(text: str) -> tuple[dict, str]:
    match = FRONT_MATTER_RE.match(text)
    if not match:
        return {}, text
    try:
        meta = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        meta = {}
    return meta, text[match.end():]


def build_heading_map(body: str) -> list[tuple[int, str]]:
    """[(offset, 'H1 > H2 > ...'), ...] in ascending offset order."""
    stack = []  # [(level, title), ...] for the current path
    heading_map = []
    for m in HEADING_RE.finditer(body):
        level = len(m.group(1))
        title = m.group(2).strip()
        stack = [h for h in stack if h[0] < level]
        stack.append((level, title))
        heading_map.append((m.start(), " > ".join(t for _, t in stack)))
    return heading_map


def location_at(offset: int, heading_map: list[tuple[int, str]]) -> str:
    location = "(preamble)"
    for h_offset, path in heading_map:
        if h_offset > offset:
            break
        location = path
    return location


def load_markdown_collection(collection_dir: Path, collection: str) -> list[dict]:
    chunks = []
    files = sorted(collection_dir.glob("*.md")) + sorted(collection_dir.glob("*.txt"))

    for path in files:
        doc_id = path.stem
        front_matter, body = split_front_matter(path.read_text(encoding="utf-8-sig"))

        date = front_matter.get("date")
        if date is not None:
            date = str(date)[:10]
        else:
            m = DATE_IN_FILENAME_RE.match(path.stem)
            date = m.group(1) if m else None

        heading_map = build_heading_map(body)
        title = front_matter.get("title") or (heading_map[0][1] if heading_map else doc_id)

        n_before = len(chunks)
        location_counts = {}
        for c in chunk_text(body):
            location = location_at(c.start, heading_map)
            sanitized_location = location.replace("/", "-")
            idx = location_counts.get(sanitized_location, 0)
            location_counts[sanitized_location] = idx + 1
            chunks.append({
                "chunk_id": f"{collection}/{doc_id}/{sanitized_location}/{idx}",
                "collection": collection,
                "doc_id": doc_id,
                "title": title,
                "date": date,
                "source_type": "markdown",
                "location": location,
                "text": c.text,
            })
        print(f"  {path.name}: {len(chunks) - n_before} chunks")

    return chunks
