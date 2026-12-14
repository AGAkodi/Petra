"""SelfGraph ingest of MultiHop-RAG articles into HydraDB.

Per article:
  * insert.text(body, source_id=url, event_time=published_at, metadata=...)  -> chunks + spaCy entities
  * insert.facts(Article + Publisher entities, PUBLISHED relation at published_at)

Both are idempotent upserts, so re-running skips work already done.
`python -m petra.graph.ingest --limit 20` is the Phase 1 gate run.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import time
from pathlib import Path

from selfgraph.ids import entity_id

from petra import config
from petra.graph.store import make_graph

log = logging.getLogger("petra.ingest")


def article_id(url: str) -> str:
    return "article:" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


def article_facts(a: dict) -> dict:
    """Article and Publisher entities linked by PUBLISHED at the publication time."""
    art_id = article_id(a["url"])
    pub_id = entity_id("Publisher", a["source"])  # selfgraph 0.3.0 needs string endpoints
    return {
        "entities": [
            {
                "id": art_id,
                "type": "Article",
                "name": a["title"],
                "external_ids": {"url": a["url"]},
                "properties": {
                    "url": a["url"],
                    "published_at": a["published_at"],
                    "date": a["published_at"][:10],
                    "category": a.get("category") or "",
                    "author": a.get("author") or "",
                    "publisher": a["source"],
                },
            },
            {"id": pub_id, "type": "Publisher", "name": a["source"]},
        ],
        "relations": [
            {
                "from_entity": pub_id,
                "type": "PUBLISHED",
                "to_entity": art_id,
                "event_time": a["published_at"],
                "properties": {"date": a["published_at"][:10], "url": a["url"]},
            }
        ],
    }


async def ingest_article(graph, a: dict) -> dict:
    t0 = time.perf_counter()
    txt = await graph.insert.text(
        a["body"],
        source_id=a["url"],
        event_time=a["published_at"],
        metadata={
            "title": a["title"],
            "publisher": a["source"],
            "category": a.get("category") or "",
            "author": a.get("author") or "",
        },
    )
    t1 = time.perf_counter()
    facts = await graph.insert.facts(article_facts(a), source_id=a["url"] + "#meta")
    t2 = time.perf_counter()
    return {
        "url": a["url"],
        "text_version": txt.source_version,
        "text_diff": str(txt.source_diff)[:80],
        "facts_version": facts.source_version,
        "extraction": txt.tiers.get("extraction"),
        "entities": len(txt.entities),
        "relations": len(txt.relations),
        "text_s": round(t1 - t0, 2),
        "facts_s": round(t2 - t1, 2),
        "warnings": sorted({getattr(w, "code", str(w)) for w in txt.warnings}),
    }


async def ingest_with_retry(graph, a: dict, tries: int = 4) -> dict:
    """Retry transient store errors (HydraDB/Docker hiccups) with backoff; re-inserts are idempotent."""
    for attempt in range(tries):
        try:
            return await ingest_article(graph, a)
        except Exception as e:  # noqa: BLE001 - logged and re-raised after the last try
            if attempt == tries - 1:
                raise
            wait = 5 * 3 ** attempt
            log.warning("retry %d for %s after %s: %s", attempt + 1, a["url"], type(e).__name__, str(e)[:160])
            await asyncio.sleep(wait)
    raise AssertionError("unreachable")


async def run(articles: list[dict], namespace: str, log_path: Path | None) -> list[dict]:
    rows = []
    async with make_graph(namespace=namespace) as graph:
        for i, a in enumerate(articles, 1):
            row = await ingest_with_retry(graph, a)
            rows.append(row)
            log.info("[%d/%d] %.1fs text, %.1fs facts, %d ents, %s | %s",
                     i, len(articles), row["text_s"], row["facts_s"], row["entities"],
                     row["text_diff"], a["title"][:60])
            if log_path:
                with log_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
    return rows


def main() -> None:
    from petra.data import load_corpus

    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--namespace", default=config.SELFGRAPH_NAMESPACE)
    p.add_argument("--log", default=None, help="append one JSON line per article")
    p.add_argument("--stamp", default=None, help="write this file when every article is in")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    corpus = load_corpus()
    arts = corpus[: args.limit] if args.limit else corpus
    t0 = time.perf_counter()
    rows = asyncio.run(run(arts, args.namespace, Path(args.log) if args.log else None))
    total = time.perf_counter() - t0
    per = total / max(len(rows), 1)
    log.info("ingested %d articles in %.1fs (%.2fs/article); projected 609: %.1f min",
             len(rows), total, per, per * 609 / 60)
    if args.stamp and len(rows) == len(arts):
        stamp = Path(args.stamp)
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text(json.dumps({"namespace": args.namespace, "articles": len(rows),
                                     "seconds": round(total, 1)}) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
