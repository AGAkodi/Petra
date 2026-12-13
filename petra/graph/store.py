"""Connections to HydraDB: the SelfGraph graph and a raw Neo4j driver for Cypher."""
from __future__ import annotations

from neo4j import AsyncGraphDatabase, GraphDatabase
from selfgraph import HydraDBStore, SelfGraph

from petra import config


def make_graph(namespace: str | None = None, **kwargs) -> SelfGraph:
    """SelfGraph on our HydraDB node, spaCy extraction pinned (no LLM at ingest)."""
    store = HydraDBStore(config.HYDRADB_URI, auth=("neo4j", config.hydradb_token()))
    return SelfGraph(
        store=store,
        namespace=namespace or config.SELFGRAPH_NAMESPACE,
        extraction="spacy",
        **kwargs,
    )


def driver():
    """Sync Neo4j driver against HydraDB (any non-empty user, token as password)."""
    return GraphDatabase.driver(config.HYDRADB_URI, auth=("neo4j", config.hydradb_token()))


def async_driver():
    return AsyncGraphDatabase.driver(config.HYDRADB_URI, auth=("neo4j", config.hydradb_token()))


def cypher(query: str, **params) -> list[dict]:
    """Run one read query on HydraDB and return rows as dicts.

    HydraDB's RETURN accepts only `alias.property` items and `count(*)`.
    SelfGraph's raw nodes are not namespace-scoped: filter on `n.ns` yourself.
    """
    # HydraDB rejects explicit transactions (driver.execute_query / session.execute_read):
    # use auto-commit session.run.
    with driver() as d, d.session() as s:
        return [r.data() for r in s.run(query, params)]
