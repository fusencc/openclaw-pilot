from __future__ import annotations

import re


def chunk_text(text: str, *, chunk_tokens: int = 900, overlap_tokens: int = 120) -> list[str]:
    """Chunk text using a deterministic four-characters-per-token approximation."""
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    size = chunk_tokens * 4
    overlap = overlap_tokens * 4
    if overlap >= size:
        raise ValueError("Chunk overlap must be smaller than chunk size")
    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + size, len(normalized))
        chunks.append(normalized[start:end])
        if end == len(normalized):
            break
        start = end - overlap
    return chunks


def representative_facts(text: str, *, limit: int = 5) -> list[tuple[str, str]]:
    sentences = [
        item.strip() for item in re.split(r"(?<=[。！？.!?])\s+", text) if len(item.strip()) >= 20
    ]
    return [(sentence[:240], sentence[:300]) for sentence in sentences[:limit]]
