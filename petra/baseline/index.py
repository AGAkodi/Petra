"""Baseline vector index: all 609 articles chunked, bge-small embeddings, saved to cache/index/."""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict
from functools import lru_cache

import numpy as np

from petra import config
from petra.baseline.chunk import Chunk, chunk_corpus

log = logging.getLogger("petra.index")

INDEX_DIR = config.CACHE_DIR / "index"
CHUNKS_FILE = INDEX_DIR / "chunks.jsonl"
VECS_FILE = INDEX_DIR / "vectors.npy"
META_FILE = INDEX_DIR / "meta.json"


def build() -> dict:
    from petra.data import load_corpus
    from petra.embed import embed_passages

    t0 = time.perf_counter()
    corpus = load_corpus()
    chunks = chunk_corpus(corpus)
    t1 = time.perf_counter()
    vecs = embed_passages([c.passage for c in chunks])
    t2 = time.perf_counter()
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with CHUNKS_FILE.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    np.save(VECS_FILE, vecs)
    meta = {"articles": len(corpus), "chunks": len(chunks), "embed_model": config.EMBED_MODEL,
            "chunk_s": round(t1 - t0, 1), "embed_s": round(t2 - t1, 1)}
    META_FILE.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


@lru_cache(maxsize=1)
def load() -> tuple[list[Chunk], np.ndarray]:
    if not VECS_FILE.exists():
        raise FileNotFoundError("baseline index missing: run `make index`")
    chunks = [Chunk(**json.loads(line)) for line in CHUNKS_FILE.open(encoding="utf-8")]
    return chunks, np.load(VECS_FILE)


def search(query_vec: np.ndarray, k: int) -> list[tuple[Chunk, float]]:
    chunks, vecs = load()
    scores = vecs @ query_vec
    top = np.argsort(-scores)[:k]
    return [(chunks[i], float(scores[i])) for i in top]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(build()))
