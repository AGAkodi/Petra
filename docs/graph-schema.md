# Graph schema: what SelfGraph 0.3.0 writes into HydraDB 0.5.0

Read from a real graph on Dec 14, 2026: 20 MultiHop-RAG articles ingested into namespace `default`
by `python -m petra.graph.ingest --limit 20` (spaCy extraction). Probe: `python -m petra.graph.inspect_schema default`.

## HydraDB query rules (learned the hard way)

| Rule | Consequence |
|---|---|
| `RETURN` takes only `alias.property` and `count(*)` | `RETURN n`, `labels(n)`, `keys(n)`, `type(r)`, `count(n)` fail. The todo's `MATCH (n) RETURN labels(n), keys(n)` gives `InvalidSyntax`. |
| A relationship pattern needs exactly one type | `-[r]->` fails. Every SelfGraph edge is `-[r:RELATES]->`, with its real type in `r.etype`. |
| No explicit transactions | Neo4j `driver.execute_query` / `session.execute_read` fail with `TransactionStartFailed`. Use auto-commit `session.run` (`petra.graph.store.cypher`). |
| Raw Cypher is not namespace-scoped | Always filter `n.ns = '<namespace>'` (also `r.ns` on edges). |
| SelfGraph id | `n.sid` (e.g. `article:3f2a...`); `n.id` is HydraDB's internal key. Full record JSON in `n.doc`. |

## Node labels (counts for 20 articles)

| Label | Count | Scalar properties (also in `n.doc`) |
|---|---|---|
| `Entity` (+ type label, e.g. `Person`, `Article`, `Publisher`) | 1,561 | `sid, ns, type, name, aliases, external_ids_json, properties_json, source_count, created_at, updated_at` |
| `Source` | 40 (20 article bodies + 20 `<url>#meta` facts sources) | `sid` = `source:<source_id>`, `ns, source_id` |
| `SourceVersion` | 40 | `sid` = `sv:<hash>`, `ns, source_id, event_time` (ISO text, `None` for facts sources), `media_type, metadata_json, created_at` |
| `Chunk` | 92 (~4.6 per article, 512-token chunks) | `sid` = `<sv id>:chunk:<n>`, `ns, index, text, start_offset, end_offset` |
| `Evidence` | 2,100 | `target_id, source_id, source_version, chunk_id, quote, confidence, start_offset, end_offset` |
| Tombstone, EntityMerge(Entry), Profile, DecisionTrace/Step, EntityEmbedding | 0 | unused so far |

`SourceVersion.metadata_json` holds our metadata: `{"author", "category", "publisher", "title"}`.

## Entity types from spaCy (20 articles)

Thing 490, Person 421, Organization 391, Place 107, Work 31, Facility 23, Group 21, **Article 20**, Event 18, Product 18,
**Publisher 14**, Law 6, Language 1. Article and Publisher come from our `insert.facts`; the rest from spaCy.
spaCy is noisy: dates and quantities become `Thing` entities ("9:33 p.m.", "five scores"), and some names keep
possessives ("Alameda Research's").

`Article` entity: id `article:<sha1(url)[:16]>`, name = title, `properties_json` holds
`url, published_at, date, category, author, publisher`.
`Publisher` entity: id `publisher:<slug>` from `selfgraph.ids.entity_id("Publisher", name)`.

## Edge types (all `[r:RELATES]`, type in `r.etype`)

| `r.etype` | From → To | Count | Notes |
|---|---|---|---|
| `HAS_VERSION` | Source → SourceVersion | 40 | structural |
| `HAS_CHUNK` | SourceVersion → Chunk | 92 | structural |
| `PUBLISHED` | Publisher → Article | 20 | ours; `r.event_time` = publish time, `properties_json` has `date, url` |
| spaCy verbs (`HAVE`, `THROW`, `FILE`, `PLEAD`, `WIN`, ...) | Entity → Entity | ~100 | uppercased verb lemma; `r.is_current`, `r.revision`, `r.event_time` |

Relations keep versions: filter `r.is_current = true` for the live one.

## Query 1: publishers and dates of the ingested articles

```cypher
MATCH (p:Publisher)-[r:RELATES]->(a:Article)
WHERE p.ns = 'default' AND r.etype = 'PUBLISHED' AND r.is_current = true
RETURN p.name AS publisher, r.event_time AS published_at, a.name AS title
ORDER BY published_at
```

Output (20 rows):

```
2023-09-26T17:01:22  The Verge                         Apple defends Google Search deal in court: ...
2023-09-26T19:11:30  The Sydney Morning Herald         ASX set to drop as Wall Street's September slump deepens
2023-10-01T14:00:29  TechCrunch                        SBF's trial starts soon, but how did he — and FTX — get here
2023-10-06T17:22:02  TechCrunch                        SBF Trial: The latest updates from the FTX collapse's courtr...
2023-10-06T21:31:00  Cnbc | World Business News Leader Amazon sellers sound off on the FTC's 'long-overdue' antitru...
2023-10-07T20:15:26  TechCrunch                        Sam Altman backs teens' startup, Google unveils the Pixel 8
2023-10-08T21:56:00  The New York Times                Which M.L.B. Playoff Team Has the Most Daunting Home Field?
2023-10-12T18:10:45  The Independent - Life and Style  A timeline of Will Smith and Jada Pinkett Smith's relationsh...
2023-10-22T21:30:14  Essentially Sports                How Did the Houston Astros Cheat in 2017? Everything to Know
2023-10-30T22:20:03  Sporting News                     Raiders vs. Lions live score, updates, highlights from NFL '...
2023-11-07T21:01:59  Sporting News                     North Texas vs. SMU odds, props, predictions: Red hot Mustan...
2023-11-13T14:37:44  TechCrunch                        More from the US v Google trial: vertical search, pre-instal...
2023-11-27T08:45:59  Mashable                          200+ of the best deals from Amazon's Cyber Monday sale
2023-11-27T11:00:44  FOX News - Entertainment          Country music couples Tim McGraw, Faith Hill and Garth Brook...
2023-11-27T22:30:42  The Guardian                      Manchester United face Galatasaray with high hopes but bad m...
2023-11-29T23:40:49  TalkSport                         Leaky defence 'isn't good enough' and 'scars' grow from thro...
2023-12-01T22:53:00  Polygon                           The best Warlock subclass, feats, and build in Baldur's Gate...
2023-12-18T17:14:20  Polygon                           How to choose the best class for you in Baldur's Gate 3
2023-12-18T22:29:26  Sporting News                     UTSA vs. Marshall odds, props, predictions: Roadrunners lay ...
2023-12-24T23:34:39  Yardbarker                        Christmas Day preview: 49ers, Ravens square off in potential...
```

Publisher names in the corpus include long forms (`Cnbc | World Business News Leader`,
`The Independent - Life and Style`, `FOX News - Entertainment`): the Phase 5 alias table must map
"CNBC", "The Independent", "Fox News" to them.

## Query 2: passages (chunks) of articles in a date window

```cypher
MATCH (s:Source)-[h:RELATES]->(v:SourceVersion)-[k:RELATES]->(c:Chunk)
WHERE s.ns = 'default' AND h.etype = 'HAS_VERSION' AND k.etype = 'HAS_CHUNK'
  AND v.event_time >= '2023-10-01' AND v.event_time < '2023-11-01'
RETURN s.source_id AS url, v.event_time AS event_time, count(*) AS chunks
ORDER BY event_time
```

Output: 8 October articles (e.g. `2023-10-01 chunks=3 techcrunch.com/2023/10/01/ftx-lawsuit-timeline/`).
ISO strings compare correctly as text, so date windows work with string bounds.
Swap the `RETURN` for `c.sid, c.text, v.metadata_json` to pull the passages themselves.
