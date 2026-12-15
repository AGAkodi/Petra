# Notes (things confirmed from source, so the next session doesn't rediscover them)

Read from github.com/hydra-db/hydradb (HEAD Dec 11 2026) and github.com/hydra-db/selfgraph (HEAD Dec 14 2026) on Dec 13, 2026.

## HydraDB 0.5.0 (Docker)

- `docker run` recipe in HydraDB README "Run with Docker"; our `make hydradb-up` follows it, pinned to `:0.5.0`.
- Docker Desktop (Windows/macOS) maps bind-mount ownership itself; the `chown 10001` step is Linux only.
- On Windows/Git Bash, docker needs `MSYS_NO_PATHCONV=1` and a `C:/...` host path, or `/data` gets rewritten. The Makefile handles it.
- `GRAPH_WAL_FLUSH_INTERVAL_MS=1` cuts write latency (SelfGraph docs/backends.md). We set it.
- Anonymous usage reporting is on by default; we set `GRAPH_USAGE_REPORT_ENABLED=false`.
- Auth: any non-empty Bolt user, token as password. Token file is random per machine (`.hydradb/auth-token`, gitignored).

## HydraDB Cypher limits that matter (SelfGraph docs/backends.md "Raw Cypher")

- `RETURN` accepts only `alias.property` items and `count(*)`. So `RETURN n`, `labels(n)`, `keys(n)`, `count(n)` do not work.
- Relations are all `[r:RELATES]` with the type in `r.etype`; typed patterns like `[r:PUBLISHED]` match nothing.
- Relations keep every version: add `r.is_current = true` for the current one.
- Raw Cypher is not namespace-scoped: always filter `n.ns = $ns`.
- SelfGraph id is `n.sid` (`n.id` is HydraDB's internal integer). Full record JSON is in `n.doc`.

## SelfGraph API (confirmed in source/docs)

- `SelfGraph(store=HydraDBStore(uri, auth=("neo4j", token)), namespace=..., extraction="spacy", embedder=...)` (src/selfgraph/client.py).
- Use as `async with SelfGraph(...) as graph:`.
- `insert.text(text, source_id=, event_time=, metadata=, chunking=, replace_source=, force=)`. Same text + same event_time + same metadata = no-op.
- `insert.facts({"entities": [...], "relations": [...]}, source_id=)`. Entity fields: id, type, name, aliases, external_ids, properties. Relation: from_entity, type, to_entity, properties, event_time, evidence. Endpoint may be an id or `{"type", "name"}`.
- `result.tiers["extraction"]` names the engine (`spacy` / `regex`); warnings `ner_extraction` / `basic_extraction`.
- `retrieve(...)` returns `reason`, `seeds`, `subgraph`, `context`, `context_records` (`kind, id, text, source_id, ...`), `tiers`.
- Namespace: `SelfGraph(namespace=...)`; stored on every node as `n.ns`. HydraDB holds one write lease per database, shared across namespaces.
- Default chunking: 512 tokens, 64 overlap; with the `tokenizer` extra counts are exact (tiktoken cl100k_base, downloaded on first use).

## LLM providers

- Groq (Dec 14, 2026): key works. Model id `openai/gpt-oss-120b` (litellm: `groq/openai/gpt-oss-120b`). The OpenAI-compatible endpoint accepts `temperature: 0` and `reasoning_effort: "low"`. Test call: "pong", 76 prompt / 18 completion tokens.

## SelfGraph 0.3.0 (installed, latest release) vs repo main docs

- PyPI `selfgraph==0.3.0` is older than the docs on main. Trust the installed source.
- `InsertResult` fields: `source_id, source_version, created_at, entities, relations, preferences, decisions, warnings, merges, tiers, source_diff` (no `status`/`outcomes`).
- `RetrievalResult`: `reason, query, strategy, seeds, subgraph, context, tiers, hubs, evidence, context_records, truncated`.
- Present on `SelfGraph`: `retrieve, check_answerable(question, terms=, as_of=, known_at=, depth=) -> AnswerabilityReport, diff(since, until=, entity=, cursor=, limit=) -> GraphDiff, find_path, neighbors, search, run_cypher, namespaces`.
- Smoke (Dec 14): one paragraph in namespace `smoke`, spaCy extraction, retrieve context contains it. spaCy maps verbs to relation types (`FOUND`, `FILE`) and dates become `Thing` entities.

## Incidents

- Dec 14 00:32 Lagos: Docker Desktop stopped mid-ingest (backend logged "stopping engine"; other Supabase/decoy stacks were starting at the time). After restart HydraDB answered `/readyz` but every SelfGraph write failed with `Neo.DatabaseError.General.UnknownError: internal query execution error`. Fix: `make hydradb-reset` (wipe store) and re-ingest, as brief section 7 predicts. With 8 GB RAM, keep other Docker stacks stopped during ingest.

## MultiHop-RAG (confirmed on load, Dec 14)

- 609 articles, 2,556 questions. Field names exactly as brief section 6.1. 49 publishers; 64 articles have author `None`.
- `question_type` values: `inference_query` 816, `comparison_query` 856, `temporal_query` 583, `null_query` 301.
- Null gold answer is exactly `Insufficient information.` (all 301), with empty `evidence_list`.
- Gold answers are short: inference is a name (271 are "Sam Bankman-Fried", 211 "Google"); comparison/temporal are mostly Yes/no but also `Consistent`, `Agree`, `Similar`, `Before`, `True`, `Agreement`, with "no" often lowercase. Prompt must allow these.
- `published_at` is `timestamp[s]` with no zone in HF; stored as UTC ISO (`+00:00`).
- No id field: question id = position in HF order (`q0000`..`q2555`). Split files store a query hash per id to catch reordering.
- Splits (seed 42, largest-remainder stratification): test 300 = 96 inference / 101 comparison / 35 null / 68 temporal; dev 60 = 19/20/7/14; nested test subset_200 = 64/67/23/46. No overlap. `write_splits` refuses to overwrite a differing file.

## Fair-baseline decisions (Phase 3)

- One passage format for every system, from `petra/prompt.py`: `[publisher | date | title]` then the text. CLAUDE.md wrote the baseline header as `title | publisher | date`; we use one shared format instead so neither side gets a formatting edge.
- Context cap: 1,024 cl100k tokens for every system (`CONTEXT_TOKEN_CAP`), applied by the shared `build_context`. Baseline chunks are 256 tokens *including* the header (32-token overlap), so top 4 fills the cap.
- Tokenizer: tiktoken `cl100k_base`, the same one SelfGraph uses with its `tokenizer` extra.
- LLM: `max_tokens=300` (answer + low reasoning), temperature 0, `reasoning_effort=low`, cached per (model, system, messages, settings).
- Official metric = MultiHop-RAG `qa_evaluate.py`: lowercased whitespace-token intersection between prediction and gold. Lenient. Strict = exact match after lowercasing, removing punctuation and a/an/the.
- litellm price table (read Dec 14, 2026, litellm 1.113.4; to be checked against provider pages in Phase 6): Groq gpt-oss-120b $0.15/M in, $0.60/M out; Cerebras gpt-oss-120b $0.35/M in, $0.75/M out.
- Dec 14 12:18: during the full ingest (with the bge index build sharing the CPU), one article's SelfGraph read hit HydraDB's default 30 s query limit (`cypher_metadata_hydration exceeded query timeout`) three times. Fix: `GRAPH_MAX_QUERY_RUNTIME_MS=120000` (env var read in HydraDB `src/bin/graph_node/config.rs`, default 30,000; HydraDB's histogram docs call 120 s a common raised value). Container recreated after a clean `docker stop -t 60`; the 100 ingested articles survived. Ingest resumed (re-inserts are no-ops).

## Audit (Dec 15)

- Strict scorer missed typographic dashes: the model writes `Bankman‑Fried` (U+2011), the gold `Bankman-Fried`.
  `normalize` now applies NFKC and drops Unicode dashes and curly quotes with the ASCII punctuation. Applied to
  both systems by recomputing scores in `petra/eval/report.py`: +4 strict for each (21/49 vs 28/49); the 7/0
  discordant pairs and p = 0.016 are unchanged. Not a change to either system.
- The 49 scored test ids are not `load_split("test", 49)`: they are the stratified `--n 40` pick plus the next 9
  ids in id order (where the `--n 300` run stopped). Listed in `results/scored_ids.json`; `--ids` reruns them.
- Rerun of both systems on those ids from the LLM cache and the live graph: same passages and answers for 49/49.
- Baseline `abstained` was always false; both systems now share `prompt.is_abstention`. The report counts
  abstentions from the text, so saved rows are reported correctly.
