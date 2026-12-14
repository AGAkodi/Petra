"""Local bge-small embedder shared by the baseline index and the graph side's ranking."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from petra import config

# bge v1.5 recommends this instruction on queries (not passages) for retrieval.
QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def model():
    import os

    from sentence_transformers import SentenceTransformer

    try:  # use the local copy once it is cached; avoids network checks on every load
        os.environ["HF_HUB_OFFLINE"] = "1"
        return SentenceTransformer(config.EMBED_MODEL, device="cpu")
    except OSError:
        os.environ["HF_HUB_OFFLINE"] = "0"
        return SentenceTransformer(config.EMBED_MODEL, device="cpu")


def embed_passages(texts: list[str], batch_size: int = 32) -> np.ndarray:
    return model().encode(texts, batch_size=batch_size, normalize_embeddings=True,
                          convert_to_numpy=True, show_progress_bar=len(texts) > 500).astype(np.float32)


def embed_query(text: str) -> np.ndarray:
    return model().encode([QUERY_INSTRUCTION + text], normalize_embeddings=True,
                          convert_to_numpy=True)[0].astype(np.float32)


class SelfGraphEmbedder:
    """Adapter with the async `embed(texts)` SelfGraph accepts as `embedder=`."""

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return embed_passages(list(texts)).tolist()
