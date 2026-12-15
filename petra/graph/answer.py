"""Graph-guided answering over the HydraDB graph that SelfGraph built.

SelfGraph's own `retrieve` takes ~4 minutes per question on the full 609-article graph on this
machine (measured 254 s on Dec 15), too slow for an eval. So this system reads the graph with one
Cypher query, Publisher -[PUBLISHED {event_time}]-> Article, and uses those edges to decide which
articles each of the 4 passage slots may come from:

  1. find the publishers the question names (aliases come from the graph's Publisher names),
  2. for each one, take the best-matching passage among that publisher's articles (graph hop),
  3. fill the remaining slots with the best passages overall (same vectors as the baseline),
  4. order passages by publication date (from the PUBLISHED edge).

Same text, same embeddings, same 4 x 256-token passages, same 1,024-token cap and same prompt as
the baseline. Nothing here reads question_type, answer or evidence_list.
"""
from __future__ import annotations

import re
import time
from functools import lru_cache

import numpy as np

from petra import config, llm
from petra.baseline import index
from petra.embed import embed_query
from petra.graph.store import cypher
from petra.prompt import build_context, clean_answer, is_abstention, messages
from petra.types import Answer, PathStep, Source

TOP_K = 4

PUBLISHED_EDGES = """
MATCH (p:Publisher)-[r:RELATES]->(a:Article)
WHERE p.ns = $ns AND r.etype = 'PUBLISHED' AND r.is_current = true
RETURN p.name AS publisher, r.event_time AS published_at, a.name AS title
"""


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s.lower())).strip()


def aliases(name: str) -> set[str]:
    """'Cnbc | World Business News Leader' -> {'cnbc | world ...', 'cnbc'}; 'The Verge' -> also 'verge'."""
    out = {_norm(name)}
    head = re.split(r"\s+[|\-]\s+", name)[0]
    out.add(_norm(head))
    for a in list(out):
        if a.startswith("the ") and len(a) > 8:
            out.add(a[4:])
    return {a for a in out if len(a) >= 3}


@lru_cache(maxsize=1)
def graph_map() -> tuple[dict[str, set[str]], dict[str, str], dict[str, set[str]]]:
    """publisher -> article titles, title -> published_at, alias -> publishers (from HydraDB)."""
    by_pub: dict[str, set[str]] = {}
    when: dict[str, str] = {}
    for row in cypher(PUBLISHED_EDGES, ns=config.SELFGRAPH_NAMESPACE):
        by_pub.setdefault(row["publisher"], set()).add(row["title"])
        when[row["title"]] = row["published_at"]
    alias_map: dict[str, set[str]] = {}
    for pub in by_pub:
        for a in aliases(pub):
            alias_map.setdefault(a, set()).add(pub)
    return by_pub, when, alias_map


def publishers_in(question: str) -> list[str]:
    """Publishers named in the question, in order of first mention (longest alias wins)."""
    _, _, alias_map = graph_map()
    q = f" {_norm(question)} "
    hits: list[tuple[int, str]] = []
    taken: list[tuple[int, int]] = []
    for a in sorted(alias_map, key=len, reverse=True):
        for m in re.finditer(rf" {re.escape(a)} ", q):
            span = (m.start(), m.end())
            if any(s < span[1] and span[0] < e for s, e in taken):
                continue
            taken.append(span)
            for pub in sorted(alias_map[a]):
                hits.append((m.start(), pub))
    seen, out = set(), []
    for _, pub in sorted(hits):
        if pub not in seen:
            seen.add(pub)
            out.append(pub)
    return out


def warm_up() -> None:
    graph_map()
    index.load()


def _select(question: str, fill: bool):
    chunks, vecs = index.load()
    scores = vecs @ embed_query(question)
    by_pub, when, _ = graph_map()
    pubs = publishers_in(question)
    picked: list[tuple[int, str | None]] = []  # (chunk index, publisher reached through the graph)
    taken: set[int] = set()
    for pub in pubs[:TOP_K]:
        titles = by_pub[pub]
        cand = [i for i, c in enumerate(chunks) if c.title in titles and i not in taken]
        if cand:
            best = max(cand, key=lambda i: scores[i])
            picked.append((best, pub))
            taken.add(best)
    if fill:
        for i in np.argsort(-scores):
            if len(picked) >= TOP_K:
                break
            if int(i) not in taken:
                picked.append((int(i), None))
                taken.add(int(i))
    picked.sort(key=lambda p: (when.get(chunks[p[0]].title) or chunks[p[0]].date or ""))
    return [(chunks[i], float(scores[i]), pub, when.get(chunks[i].title)) for i, pub in picked], pubs


def _answer(question: str, fill: bool, system: str) -> Answer:
    t0 = time.perf_counter()
    hits, pubs = _select(question, fill)
    context, used = build_context([c.passage for c, *_ in hits])
    hits = hits[:used]
    retrieval_ms = (time.perf_counter() - t0) * 1000
    path: list[PathStep] = [PathStep(kind="question_publisher", id=p, label="named in question") for p in pubs]
    for c, s, pub, published in hits:
        if pub:
            path.append(PathStep(kind="edge", id=f"{pub} -[PUBLISHED]-> {c.title}", label=str(published)))
        path.append(PathStep(kind="passage", id=c.id, label=f"similarity {s:.3f}"))
    if not hits:
        return Answer(text=config.NULL_ANSWER, path=path, sources=[], prompt_tokens=0, completion_tokens=0,
                      retrieval_ms=round(retrieval_ms, 1), llm_ms=0.0, abstained=True)
    r = llm.complete(messages(question, context), system=system)
    text = clean_answer(r.text)
    return Answer(
        text=text,
        path=path,
        sources=[Source(url=c.url, title=c.title, publisher=c.publisher, date=c.date, text=c.text,
                        passage_id=c.id) for c, *_ in hits],
        prompt_tokens=r.prompt_tokens,
        completion_tokens=r.completion_tokens,
        retrieval_ms=round(retrieval_ms, 1),
        llm_ms=r.llm_ms,
        abstained=is_abstention(text),
    )


def hybrid(question: str, as_of: str | None = None) -> Answer:
    return _answer(question, fill=True, system="hybrid")


def graph_only(question: str, as_of: str | None = None) -> Answer:
    return _answer(question, fill=False, system="graph_only")
