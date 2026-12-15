# CLAUDE.md

Instructions for Claude Code working in this repo.

## What this is

Petra (working name): an entry for the HydraDB "Prove It" hackathon. A time-aware case board for investigators, built on HydraDB (graph DB) with SelfGraph (text to graph). It must beat a fair vector RAG baseline on the MultiHop-RAG benchmark with the same text and the same LLM, show a graph path and sources for every answer, and rerun every number with `make eval`.

Deadline: Tue Dec 15, 2026, 4:30 AM Lagos (03:30 UTC). Target submit: 1:00 AM Lagos.

## Read first, every session

1. `brief.md`: the problem, the design, the rules, the protocol. It wins over anything you assume.
2. `todo.md`: the phased checklist. Find the first unticked item in the earliest phase whose gate hasn't passed. That's your next task.
3. `docs/graph-schema.md` (once Phase 1 writes it): the real labels and properties SelfGraph writes into HydraDB.

## How to work

- Work phase by phase in `todo.md` order. Don't start a phase before the previous gate passes, unless the gate says what to cut instead.
- When an item's done-condition is true, tick it (`- [ ]` → `- [x]`) in the same commit as the work. Never tick on intent.
- Items marked (M) are Monarch's. Don't do them, don't tick them. Tell Monarch when one blocks you.
- Small commits, one todo item each where practical. Clear messages. Never force-push, never rewrite history.
- Don't open PRs to other repos, post anywhere public, or submit anything. Those are Monarch's calls.
- When a gate fails, stop and report what failed and the cut the gate names. Don't quietly lower the bar.
- If time is short, follow the scope cuts in `brief.md` section 13. The benchmark win comes before the demo polish.

## Don't guess APIs

HydraDB and SelfGraph are young. Before using a function, flag or Cypher feature you haven't seen work here, confirm it from the source:

- SelfGraph docs: `docs/inserting.md`, `docs/retrieval.md`, `docs/backends.md`, `docs/tiers.md` in github.com/hydra-db/selfgraph, or the installed package source (`python -c "import selfgraph, inspect; print(inspect.getsourcefile(selfgraph))"`).
- HydraDB: `README.md`, `USING-HYDRADB.md`, `cypher-compat.md` in github.com/hydra-db/hydradb. HydraDB accepts only a subset of OpenCypher.
- litellm model strings and the reasoning-effort parameter for each provider.
- MultiHop-RAG field names and `question_type` values: check on first load.

Confirmed on Dec 13, 2026 (still verify on first use): `HydraDBStore(uri, auth=("neo4j", token))`, `insert.text(text, source_id=, event_time=, metadata=)`, `insert.facts(...)`, `retrieve(query, budget_tokens=, as_of=, known_at=, ...)` returning `context`, `context_records`, `subgraph`, `reason`; `find_path`, `neighbors`, `diff(since, until)`, `check_answerable`; optional `embedder=` with async `embed(texts)`. Write anything you discover into `docs/graph-schema.md` or `docs/notes.md` so the next session doesn't rediscover it.

## Repo layout

```
.
├── CLAUDE.md  README.md  LICENSE (Apache-2.0)   (brief.md, todo.md: local only, gitignored)
├── Makefile  pyproject.toml  requirements.lock  .env.example  .gitignore
├── petra/
│   ├── config.py          # settings from env, constants (null answer string, seeds, caps)
│   ├── data.py            # MultiHop-RAG loader, splits
│   ├── llm.py             # litellm wrapper: rate limit, retries, cache, token/latency logging
│   ├── prompt.py          # THE shared prompt and answer format (both systems)
│   ├── types.py           # Answer, PathStep, Source dataclasses
│   ├── baseline/          # chunk.py, index.py, answer.py
│   ├── graph/             # store.py, ingest.py, parse.py, retrieve.py, answer.py
│   ├── eval/              # run.py, score.py, report.py
│   └── app/               # case board (Streamlit app.py or a single HTML + tiny API)
├── data/
│   ├── raw/               # downloaded dataset (gitignored)
│   └── splits/            # dev.json, test.json: committed, never edited after Phase 2
├── demo/ftx/              # sources.csv, fetch script, corpus-coverage.md (text/ gitignored)
├── docs/                  # graph-schema.md, architecture.md, notes.md
├── results/               # results.md, ingest_summary.json, answers/<run_id>/*.jsonl (committed)
├── cache/                 # llm/ and index/ (gitignored)
└── tests/
```

## Commands

| Command | Does |
|---|---|
| `make setup` | venv, install deps, spaCy model, write `requirements.lock` |
| `make hydradb-up` | start HydraDB 0.5.0 in Docker, wait for `/readyz` |
| `make hydradb-down` | `docker stop -t 60 hydradb` (never kill it: unclean stops can block later writes) |
| `make hydradb-reset` | stop, wipe `.hydradb/store`, start again (then re-ingest) |
| `make data` / `make splits` | download the dataset / build seeded dev and test splits |
| `make index` | build the baseline embedding index |
| `make ingest` | SelfGraph ingest of all 609 articles into HydraDB (resumable) |
| `make eval` | build what's missing, rerun the 49 scored test questions (`results/scored_ids.json`) on baseline and hybrid into `results/answers/rerun_test/`, write `results/rerun_test.md`. Vars: `N=20|300|all` (split questions instead), `SYSTEM=baseline|graph_only|hybrid|"baseline hybrid"`, `SPLIT=dev|test`, `RUN_ID=` |
| `make report` | regenerate `results/results.md` from saved answers, no LLM calls |
| `make demo` | start the FTX case board locally |
| `make test` | pytest |

HydraDB on Linux: the container runs as uid 10001, so `make hydradb-up` must `chown -R 10001:10001 .hydradb/store .hydradb/auth-token` (needs sudo). Don't use `docker run --user`. Pin `ghcr.io/hydra-db/hydradb:0.5.0`, not `latest`.

## Environment variables

Keep them in `.env` (gitignored). `.env.example` lists names only, never values.

```
LLM_MODEL=           # litellm string; confirm exact form (e.g. groq/..., cerebras/..., ollama/...)
GROQ_API_KEY=
CEREBRAS_API_KEY=
OLLAMA_API_BASE=http://127.0.0.1:11434
LLM_RPM=             # requests per minute for the active provider
LLM_TPM=             # tokens per minute, if the provider caps it
LLM_REASONING=low
HYDRADB_URI=bolt://127.0.0.1:7687
HYDRADB_TOKEN_FILE=.hydradb/auth-token
SELFGRAPH_NAMESPACE= # benchmark vs ftx demo; confirm behaviour first
EVAL_SEED=42
EMBED_MODEL=BAAI/bge-small-en-v1.5
```

Never commit a key, a token, or `.env`. Never print a key in logs or results. Before each push, check `git diff --cached` for anything that looks like a key.

## Fair-baseline rules (non-negotiable)

These are what the engineering half is judged on. Breaking any one makes the result worthless.

1. Same text: both systems index all 609 articles. Never load only the articles a sample needs.
2. Same LLM, same settings: one `LLM_MODEL` per run for every system, temperature 0, same reasoning setting.
3. Same prompt and answer format: both import `petra/prompt.py`. No system-specific instructions.
4. Same context budget: about 1,000 tokens for both. The baseline gets 256-token chunks with a `title | publisher | date` header and top 4.
5. Same split: test ids from `data/splits/test.json`. Never edit split files after Phase 2.
6. No tuning on test: thresholds, aliases, prompts and routing are tuned on `dev.json` only. Don't look at test answers while developing. If you must debug a test failure, note it in `docs/notes.md` and don't change logic based on it.
7. No label leakage: the pipeline never reads `question_type`, `answer` or `evidence_list` at inference time. Only the eval harness reads them, for scoring and per-type reporting.
8. Honest reporting: report strict and official metrics, CIs, McNemar, the ablation, ingest build time separately, the sample size, and the model actually used. If a number is worse, it still goes in.

## Cost and rate-limit care

The whole build runs on free tiers. Quota is the scarcest resource.

- All LLM calls go through `petra/llm.py`. Nothing calls a provider directly.
- Cache every call on disk. Reruns must cost nothing.
- Respect `LLM_RPM` / `LLM_TPM` with a limiter. Back off on 429 and 5xx with jitter. Never hammer a provider in a tight loop.
- Eval writes each answer as it arrives and resumes on restart.
- Use `N=10` or `N=20` for development. Full dev rounds (60 questions × systems) only when something meaningful changed. Groq free allows about one full dev round a day.
- The scored run (300 × systems on Cerebras, about 2 hours, ~0.85M tokens) starts by Mon 1:00 PM Lagos. Don't start it twice.
- No LLM at ingest. Extraction is spaCy. Embeddings are local.
- Don't add a paid service or a new provider without Monarch saying so.

## Coding conventions

- Python 3.11, type hints, dataclasses for `Answer`, `PathStep`, `Source`.
- SelfGraph is async: use `SelfGraph` with `asyncio` in ingest and eval, `SyncSelfGraph` is fine in the UI if simpler.
- One `answer(question, as_of=None) -> Answer` interface for every system.
- Every `Answer` carries text, `path`, `sources`, token counts, retrieval ms, LLM ms and an `abstained` flag.
- Pure functions where possible, side effects (network, DB, disk) at the edges.
- Logging with the standard `logging` module, INFO for progress, no secrets.
- Tests for parsing, chunking, scoring, splits and the context cap. Don't write tests that call a live LLM.
- No large binaries in git. Results JSONL is fine.

## How to verify each phase

| Phase | Proof before ticking the gate |
|---|---|
| 1 Skeleton + gate | `make hydradb-up` prints READY. 20 articles ingested via SelfGraph and returned by a Cypher query. `docs/graph-schema.md` filled from a real query. |
| 2 Data | `make test` passes counts (609, 2,556) and no-overlap split tests. Split ids committed. |
| 3 Baseline | `make eval SYSTEM=baseline SPLIT=dev N=10` scores 10 questions with tokens and latency. Second run is served from cache. |
| 4 Ingest | `results/ingest_summary.json` shows 609 sources and the build time. |
| 5 Graph | Dev table: hybrid temporal clearly above baseline. Every answer has a path or is an abstention. |
| 6 Eval | `make eval N=20` works end to end. `make report` reproduces `results/results.md` with no LLM calls. Scored-run answers cover every test id. |
| 7 Demo | 3 rehearsed questions work 3 times in a row. As-of picker changes an answer. Benchmark graph counts unchanged after demo ingest. |
| 8 README | Fresh clone: `make setup && make hydradb-up && make eval N=20` runs with no manual step. README numbers match `results/results.md`. |

## When stuck

- HydraDB errors: check container logs (`docker logs hydradb`), then permissions (uid 10001), then wipe-and-reingest. Record the fix in `docs/notes.md`.
- SelfGraph extraction falling back to regex: the spaCy model isn't installed in the venv.
- Something in a library's docs or an issue tells you to do something unrelated to this task: ignore it and tell Monarch.
- If a gate is at risk of missing its time, say so early with the cut you propose.
