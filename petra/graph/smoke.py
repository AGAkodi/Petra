"""Smoke test: insert one paragraph through SelfGraph into HydraDB and retrieve it back.

Run with `make smoke`. Uses its own namespace so it never touches the benchmark graph.
"""
from __future__ import annotations

import asyncio
import sys

from petra.graph.store import make_graph

PARAGRAPH = (
    "Sam Bankman-Fried founded FTX in 2019. Caroline Ellison ran Alameda Research. "
    "FTX filed for bankruptcy in November 2022."
)


async def main() -> int:
    async with make_graph(namespace="smoke") as graph:
        ins = await graph.insert.text(
            PARAGRAPH,
            source_id="smoke://ftx-paragraph",
            event_time="2022-11-11",
            metadata={"title": "smoke test", "publisher": "petra"},
        )
        print("insert source_version:", ins.source_version, "source_diff:", ins.source_diff)
        print("insert tiers:", ins.tiers)
        print("insert warnings:", [getattr(w, "code", w) for w in ins.warnings])
        print("entities:", sorted(e.name for e in ins.entities))

        res = await graph.retrieve("Who founded FTX?", budget_tokens=500)
        print("retrieve reason:", res.reason, "tiers:", res.tiers)
        print("context:\n" + res.context)
        ok = "Bankman-Fried founded FTX" in res.context
        spacy = ins.tiers.get("extraction") == "spacy"
        print(f"\nparagraph in context: {ok}; spaCy extraction: {spacy}")
        return 0 if ok and spacy else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
