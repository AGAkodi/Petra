"""Vector RAG baseline: top-4 chunks by bge-small similarity, shared prompt, shared cap."""
from __future__ import annotations

import time

from petra import llm
from petra.baseline import index
from petra.embed import embed_query
from petra.prompt import build_context, clean_answer, is_abstention, messages
from petra.types import Answer, PathStep, Source

TOP_K = 4
SYSTEM = "baseline"


def retrieve(question: str, k: int = TOP_K):
    return index.search(embed_query(question), k)


def answer(question: str, as_of: str | None = None) -> Answer:
    """`as_of` is accepted for interface parity; the baseline has no notion of time beyond headers."""
    t0 = time.perf_counter()
    hits = retrieve(question)
    context, used = build_context([c.passage for c, _ in hits])
    retrieval_ms = (time.perf_counter() - t0) * 1000
    hits = hits[:used]
    r = llm.complete(messages(question, context), system=SYSTEM)
    text = clean_answer(r.text)
    return Answer(
        text=text,
        path=[PathStep(kind="passage", id=c.id, label=f"similarity {s:.3f}") for c, s in hits],
        sources=[Source(url=c.url, title=c.title, publisher=c.publisher, date=c.date, text=c.text,
                        passage_id=c.id) for c, _ in hits],
        prompt_tokens=r.prompt_tokens,
        completion_tokens=r.completion_tokens,
        retrieval_ms=round(retrieval_ms, 1),
        llm_ms=r.llm_ms,
        abstained=is_abstention(text),
    )
