"""Probe what SelfGraph wrote into HydraDB. Output feeds docs/graph-schema.md.

HydraDB RETURN accepts only `alias.property` and `count(*)`, so we probe each
known SelfGraph kind label and read the full record from `n.doc` (JSON).
"""
from __future__ import annotations

import json
import sys

from neo4j.exceptions import Neo4jError

from petra.graph.store import cypher

KINDS = ["Entity", "Source", "SourceVersion", "Chunk", "Evidence", "Tombstone",
         "EntityMerge", "EntityMergeEntry", "Profile", "DecisionTrace", "DecisionStep",
         "EntityEmbedding", "_SgWriteLock"]


def try_q(q: str, **p):
    try:
        return cypher(q, **p)
    except Neo4jError as e:
        return f"ERROR {e.code}: {e.message[:160]}"


def main(ns: str) -> None:
    print("## labels(n)/keys(n) probe (todo.md's suggested query)")
    print(try_q("MATCH (n) RETURN labels(n), keys(n) LIMIT 3"))

    print("\n## count per kind label (ns =", ns, ")")
    for k in KINDS:
        rows = try_q(f"MATCH (n:{k}) WHERE n.ns = $ns RETURN count(*) AS c", ns=ns)
        print(f"{k:18} {rows}")

    print("\n## sample doc keys per kind")
    for k in ["Entity", "Source", "SourceVersion", "Chunk", "Evidence"]:
        rows = try_q(f"MATCH (n:{k}) WHERE n.ns = $ns RETURN n.sid AS sid, n.doc AS doc LIMIT 2", ns=ns)
        if isinstance(rows, str) or not rows:
            print(k, rows)
            continue
        for r in rows:
            doc = json.loads(r["doc"]) if r.get("doc") else {}
            print(f"{k}: sid={r['sid']}\n   doc keys={sorted(doc)}")
            short = {kk: (str(v)[:80]) for kk, v in doc.items()}
            print("   doc=", json.dumps(short)[:700])

    print("\n## entity types")
    print(try_q("MATCH (n:Entity) WHERE n.ns = $ns RETURN n.type AS type, count(*) AS c ORDER BY c DESC LIMIT 15", ns=ns))

    print("\n## relation sample (RELATES, type in r.etype)")
    print(try_q("MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE a.ns = $ns "
                "RETURN a.name AS a, r.etype AS etype, b.name AS b, r.is_current AS cur LIMIT 8", ns=ns))
    print(try_q("MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE a.ns = $ns RETURN r.etype AS etype, count(*) AS c "
                "ORDER BY c DESC LIMIT 10", ns=ns))
    rows = try_q("MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE a.ns = $ns AND r.etype = 'PUBLISHED' "
                 "RETURN r.doc AS doc LIMIT 1", ns=ns)
    print("PUBLISHED relation doc:", rows if isinstance(rows, str) else (rows[0]["doc"][:700] if rows else None))

    print("\n## other edge types touching chunks/sources")
    for q in ["MATCH (s:Source)-[r]->(v) WHERE s.ns = $ns RETURN type(r) AS t, count(*) AS c",
              "MATCH (c:Chunk)-[r]->(v) WHERE c.ns = $ns RETURN type(r) AS t, count(*) AS c",
              "MATCH (v)-[r]->(c:Chunk) WHERE c.ns = $ns RETURN type(r) AS t, count(*) AS c"]:
        print(q, "\n  ->", try_q(q, ns=ns))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "default")
