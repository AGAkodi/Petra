"""Ingest summary: counts read back from HydraDB plus build time from the ingest log.

Writes results/ingest_summary.json. Build cost is reported separately from per-question cost:
ingest uses spaCy and makes no LLM calls, so its LLM cost is $0.
"""
from __future__ import annotations

import json
import statistics
import sys

from petra import config
from petra.graph.store import cypher

LABELS = ["Entity", "Source", "SourceVersion", "Chunk", "Evidence"]


def counts(ns: str) -> dict:
    out = {lbl: cypher(f"MATCH (n:{lbl}) WHERE n.ns = $ns RETURN count(*) AS c", ns=ns)[0]["c"] for lbl in LABELS}
    out["Article"] = cypher("MATCH (n:Article) WHERE n.ns = $ns RETURN count(*) AS c", ns=ns)[0]["c"]
    out["Publisher"] = cypher("MATCH (n:Publisher) WHERE n.ns = $ns RETURN count(*) AS c", ns=ns)[0]["c"]
    out["relations_current"] = cypher(
        "MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE r.ns = $ns AND r.is_current = true RETURN count(*) AS c",
        ns=ns)[0]["c"]
    out["article_sources"] = cypher(
        "MATCH (s:SourceVersion) WHERE s.ns = $ns AND s.media_type = 'text/plain' RETURN count(*) AS c", ns=ns)[0]["c"]
    return out


def main(ns: str = "default") -> None:
    log_rows = [json.loads(line) for line in (config.RESULTS_DIR / "ingest.jsonl").open(encoding="utf-8")]
    by_url = {r["url"]: r for r in log_rows}  # last run per article
    secs = [r["text_s"] + r["facts_s"] for r in by_url.values()]
    stamp = config.ROOT / ".stamps" / f"ingest-{ns}"
    summary = {
        "namespace": ns,
        "articles_logged": len(by_url),
        "complete": stamp.exists(),
        "wall_clock_s": json.loads(stamp.read_text())["seconds"] if stamp.exists() else None,
        "sum_article_s": round(sum(secs), 1),
        "median_article_s": round(statistics.median(secs), 2) if secs else None,
        "p95_article_s": round(sorted(secs)[int(0.95 * (len(secs) - 1))], 2) if secs else None,
        "extraction": sorted({r["extraction"] for r in by_url.values()}),
        "llm_calls": 0,
        "llm_cost_usd": 0.0,
        "graph": counts(ns),
    }
    path = config.RESULTS_DIR / "ingest_summary.json"
    path.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
