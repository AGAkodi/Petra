"""Baseline chunker: 256-token chunks (cl100k), each carrying the shared header line.

The header counts toward the 256 tokens, so 4 chunks fill the shared ~1,024-token context cap.
"""
from __future__ import annotations

from dataclasses import dataclass

from petra.prompt import _encoder, count_tokens, format_passage, passage_header

CHUNK_TOKENS = 256
OVERLAP_TOKENS = 32


@dataclass
class Chunk:
    id: str
    url: str
    title: str
    publisher: str
    date: str
    text: str  # body slice only
    passage: str  # header + text, what goes into the prompt


def chunk_article(a: dict, art_idx: int, size: int = CHUNK_TOKENS, overlap: int = OVERLAP_TOKENS) -> list[Chunk]:
    enc = _encoder()
    date = a["published_at"][:10]
    header = passage_header(a["source"], date, a["title"])
    body_room = size - count_tokens(header + "\n")
    toks = enc.encode(a["body"], disallowed_special=())
    out, start, i = [], 0, 0
    while start < len(toks):
        piece = enc.decode(toks[start:start + body_room])
        passage = format_passage(a["source"], date, a["title"], piece)
        out.append(Chunk(f"a{art_idx:03d}-c{i:03d}", a["url"], a["title"], a["source"], date, piece, passage))
        if start + body_room >= len(toks):
            break
        start += body_room - overlap
        i += 1
    return out


def chunk_corpus(corpus: list[dict]) -> list[Chunk]:
    return [c for i, a in enumerate(corpus) for c in chunk_article(a, i)]
