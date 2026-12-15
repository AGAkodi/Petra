# todo: Petra, from empty repo to submitted MVP

Tick each box (`- [x]`) when its done-condition is true, not before. Each phase ends with a gate. Don't start the next phase until the gate passes, unless the gate says what to cut instead.

All times are Lagos (UTC+1). Deadline: **Tue Dec 15, 4:30 AM**. Target submit: **Tue 1:00 AM**. Details and reasons are in `brief.md`.

Legend: (M) = Monarch does it. Everything else Claude Code can do in the repo.

---

## Phase 0: Accounts and decisions (Sun 10:30 PM to 11:00 PM)

- [ ] (M) Register on Luma (https://luma.com/hlswhrnt). Done when: registration confirmed.
- [ ] (M) Post two questions in the organisers' Discord: does MultiHop-RAG count with no official test split, and what exactly is submitted (repo, form, video, length limits). Done when: posted. Record answers in `brief.md` section 5 when they arrive.
- [ ] (M) Create a free Groq account and API key. Done when: key saved locally as `GROQ_API_KEY` in `.env` (never committed).
- [ ] (M) Try the Cerebras trial (card on file, $5 credit). Done when: you know if it's accepted. If not, the scored run uses Ollama + Llama 3.1 8B (200 questions).
- [ ] (M) Create a fresh public repo under AGAkodi with an Apache-2.0 licence. Done when: repo exists and is cloned locally.
- [ ] (M) Machine ready with Docker and 8 GB+ RAM (16 GB for Ollama). Done when: `docker run hello-world` works.
- [x] Copy `brief.md`, `todo.md` and `CLAUDE.md` into the repo root and commit. Done when: on the default branch.

**Gate 0:** repo cloned, Docker works, Groq key works with a one-line test call, and the scored-run provider is decided (Cerebras or Ollama).

---

## Phase 1: Skeleton and the HydraDB + SelfGraph gate (Sun 11:00 PM to Mon 1:00 AM)

- [x] Create the layout from `CLAUDE.md` (package `petra/`, `Makefile`, `pyproject.toml`, `.env.example`, `.gitignore`, `tests/`). Done when: `make help` lists targets.
- [x] `.gitignore` covers `.env`, `.hydradb/`, `data/raw/`, `.venv/`, `cache/`, `demo/ftx/text/`. Done when: `git status` shows none of them after setup.
- [x] `make setup`: venv, `pip install "selfgraph[ner]" sentence-transformers litellm neo4j datasets streamlit pytest`, `python -m spacy download en_core_web_sm`, pinned versions written to `requirements.lock`. Done when: `python -c "import selfgraph, spacy; spacy.load('en_core_web_sm')"` succeeds.
- [x] `make hydradb-up`: token file, store dir, chown to 10001 on Linux, `docker run` of `ghcr.io/hydra-db/hydradb:0.5.0` per the HydraDB README, wait for `curl -fsS http://127.0.0.1:9090/readyz`. Done when: prints READY.
- [x] `make hydradb-down` uses `docker stop -t 60 hydradb`. `make hydradb-reset` wipes `.hydradb/store`. Done when: both work.
- [x] Smoke: connect `HydraDBStore` from SelfGraph, `insert.text` one short paragraph with `source_id` and `event_time`, `retrieve` it back. Done when: `result.context` contains the paragraph and `result.warnings`/tiers show spaCy (not regex) extraction.
- [x] Ingest 20 MultiHop-RAG articles (temporary quick loader is fine) with `source_id=url`, `event_time=published_at`, metadata. Time it. Done when: 20 in, seconds per article logged.
- [x] Inspect what SelfGraph wrote: `MATCH (n) RETURN labels(n), keys(n) LIMIT 25` and a relation sample, through the Neo4j driver against HydraDB. Done when: the real labels and property names are written into `docs/graph-schema.md`.
- [x] One hand-written Cypher query on HydraDB returns the 20 articles' publishers and dates. Done when: query and output pasted into `docs/graph-schema.md`.

**Gate 1 (hard, by 1:00 AM Monday):** 20 articles ingested, queried back through Cypher, and the per-article time is known. Projected full ingest (609 × seconds per article) is under 6 hours. If not: post in the organisers' Discord with the error, try `insert.sync` or fewer chunks, and keep working on Phase 2 and 3 meanwhile.

---

## Phase 2: Data and splits (Mon 1:00 AM to 1:30 AM)

- [x] `make data`: download `yixuantt/MultiHopRAG` (configs `corpus` and `MultiHopRAG`) to `data/raw/`. Done when: 609 articles and 2,556 questions load.
- [x] Confirm field names (`title, body, source, published_at, url, category, author`; `query, answer, question_type, evidence_list`) and the exact `question_type` values. Done when: `petra/data.py` uses the real names and a test asserts the counts.
- [x] Confirm the gold answer string for null questions (expected "Insufficient information."). Done when: constant set in config and a test checks it.
- [x] `make splits`: seed 42, stratified by type, 60 dev and 300 test (200-question test subset also defined for the Ollama path), no overlap. Ids saved to `data/splits/dev.json` and `data/splits/test.json`, committed. Done when: test proves no overlap and counts per type match (about 96 / 100 / 68 / 36 for test).
- [x] Search the corpus for "FTX" and "Bankman-Fried". Done when: count and article list written to `demo/ftx/corpus-coverage.md`. This decides Phase 7's data source.

**Gate 2:** loader and splits committed and tested. Split files never change after this point (changing them invalidates every result).

---

## Phase 3: LLM client, baseline and eval skeleton (Mon 1:30 AM to 2:30 AM)

- [x] `petra/llm.py`: one function over litellm, model from `LLM_MODEL`, temperature 0, reasoning low (confirm the parameter name per provider), rate limiter from `LLM_RPM` / `LLM_TPM`, retries with exponential backoff on 429 and 5xx, returns text, tokens and latency. Done when: one Groq call returns with token counts.
- [x] Disk cache keyed by (model, system, prompt hash) under `cache/llm/`, so reruns and restarts don't spend quota. Done when: a second identical call returns instantly from cache.
- [ ] `petra/prompt.py`: one shared prompt and one-line answer format (yes/no, a name, before/after style, or "Insufficient information."). Done when: both systems import it and nothing else defines a prompt.
- [x] Baseline chunker: 256-token chunks with a header line `title | publisher | date`. Done when: unit test checks header and size.
- [x] Baseline index: `BAAI/bge-small-en-v1.5` embeddings of all chunks saved to `cache/index/`. Done when: `make index` builds it and reports time.
- [x] `baseline.answer(q)`: top 4 chunks, shared prompt, returns the `Answer` object with sources. Done when: answers 10 dev questions end to end on Groq.
- [x] `petra/eval/run.py` skeleton: runs a system over a split, writes one JSON line per question to `results/answers/<run_id>/<system>.jsonl` as it goes, skips ids already written (resume). Done when: kill mid-run and restart continues where it stopped.
- [x] `petra/eval/score.py`: strict normalised match and the official word-overlap metric. Done when: unit tests cover both on hand-made examples.

**Gate 3:** `make eval SYSTEM=baseline SPLIT=dev N=10` answers 10 questions with tokens and time logged, and scores them.

---

## Phase 4: Full graph ingest (start Mon 2:30 AM, runs in background)

- [x] `petra/graph/ingest.py`: per article, `insert.text(body, source_id=url, event_time=published_at, metadata=...)` and `insert.facts` for Article and Publisher entities and the published relation with `event_time`. Resumable (identical re-inserts are no-ops). Done when: re-running on the 20 test articles changes nothing.
- [x] `make ingest`: runs over all 609 articles, logs progress and per-article time to `results/ingest.log`, writes a stamp file when complete. Done when: started in the background and logging.
- [x] Ingest summary script: entity, relation, passage counts and total build time to `results/ingest_summary.json`. Done when: written after ingest completes.

**Gate 4 (check after sleep, Mon 9:00 AM):** all 609 articles in, summary written. If ingest died, resume it first thing.

Sleep Mon 3:00 AM to 9:00 AM.

---

## Phase 5: Graph query and answer (Mon 9:00 AM to 1:00 PM)

- [ ] Publisher list and aliases built from the corpus. Done when: every corpus publisher is matched by its own name in a unit test.
- [ ] `petra/graph/parse.py`: finds publishers, time words, explicit dates and entity names in a question. Never reads `question_type`. Done when: unit tests on 15 dev questions pass.
- [ ] `petra/graph/retrieve.py`: Cypher on HydraDB for a publisher's articles (with optional date window), SelfGraph `retrieve(..., budget_tokens, as_of)` for entity walks, bge-small ranking of candidate passages, small vector top-k merge. Done when: returns passages with publisher, date and source URL for 10 dev questions.
- [ ] Context builder: same ~1,000-token cap as baseline, `[publisher | date | title]` prefix, sorted by date for time questions. Done when: test asserts the cap.
- [ ] Abstention: `check_answerable` plus rules (named publisher with no article, no passage above a threshold tuned on dev only). Done when: null dev questions abstain and non-null ones mostly don't.
- [ ] `graph.answer(q, as_of=None)`: returns `Answer` with `path` (publisher → article → date → passage id) and `sources`. Done when: every answer in a 10-question run has a non-empty path or is an abstention.
- [ ] Ablation switches: `graph_only` (no vector merge) and `hybrid`. Done when: both selectable via `SYSTEM=`.
- [ ] One full dev round on Groq: 60 questions × baseline and hybrid. Done when: per-type dev table printed.

**Gate 5 (Mon 1:00 PM):** hybrid's dev temporal score is clearly above baseline and inference isn't more than a few points below. If not: cut to the temporal and null paths only (route other questions to the baseline context) and move on. Do not tune on the test split.

---

## Phase 6: Scored run and `make eval` (start Mon 1:00 PM)

- [ ] `make eval` target: builds what's missing (data, splits, index, ingest via stamp files), runs baseline, graph_only and hybrid on the test split, scores, writes `results/results.md`. `N=300` default, `N=all` for 2,556, `N=20` for a quick check. Done when: `make eval N=20` works end to end.
- [ ] `petra/eval/report.py`: accuracy per type and overall (strict and official), 95% bootstrap CI per system, McNemar between baseline and hybrid, mean and p50/p95 latency, mean tokens, cost per question at $0 and at list price (price and date read stored in config). Ingest time and cost reported separately. Done when: report regenerates from saved answers without any LLM call (`make report`).
- [ ] Switch `LLM_MODEL` to the scored-run provider (Cerebras, or Ollama with N=200). Done when: one call works with that config.
- [ ] Start the scored run in the background. Done when: answers are appending to `results/answers/<run_id>/`.
- [ ] Check progress every hour. Restart on failure (it resumes). Done when: all systems have answers for every test id.
- [ ] Commit the answer files and `results/results.md`. Done when: pushed.

**Gate 6:** `results/results.md` has the full table for the test split, generated by `make eval`, with margins and the McNemar p-value.

---

## Phase 7: FTX case board (Mon 1:00 PM to 7:00 PM, while the scored run goes)

- [ ] Decide the corpus from `demo/ftx/corpus-coverage.md`: benchmark articles if 10 or more cover FTX, otherwise 15 to 20 public documents. Done when: decision written in that file.
- [ ] If external docs: `demo/ftx/sources.csv` (`doc_id, url, title, outlet, published_date, doc_type, retrieved_at`), fetch script, government docs stored in full, news text kept out of git. Done when: every row has a date and URL.
- [ ] Ingest the demo corpus into its own namespace (confirm `SELFGRAPH_NAMESPACE` behaviour first). Done when: the benchmark graph's counts are unchanged afterwards.
- [ ] Label key claims alleged / testified / found by the court. Name only people with public court outcomes. Done when: labels visible in the UI.
- [ ] `make demo` starts the one-page board: question box, answer card with path and sources, timeline, entities, "as of" date picker, "what changed between A and B" panel (`graph.diff`). Done when: runs locally on Groq.
- [ ] Rehearse 3 demo questions (one before/after, one as-of, one abstention). Done when: each works 3 times in a row.

**Gate 7:** the board answers the 3 rehearsed questions on screen with path and sources, and the as-of picker visibly changes an answer.

---

## Phase 8: README and fresh-clone test (Mon 7:00 PM to 9:00 PM)

- [ ] README: one-line pitch that names the shared skill (dated, attributed claims across sources), results table with margins, ablation, how HydraDB and SelfGraph are used, how to rerun, honest limits (no official split, 300-question sample, spaCy extraction quality, model used), go-to-market and price, ethics line. Done when: a stranger could rerun from it.
- [ ] `docs/architecture.md` with the diagram from `brief.md`. Done when: linked from README.
- [ ] Licence file is Apache-2.0. Done when: present at repo root.
- [ ] Fresh-clone test in a new directory: `make setup && make hydradb-up && make eval N=20`. Done when: completes without manual steps.
- [ ] Secret check: `git log -p | grep -iE "gsk_|csk-|api_key"` finds nothing. Done when: clean.

**Gate 8:** a clean clone runs end to end and the README numbers match `results/results.md`.

---

## Phase 9: Video, go-to-market and submission (Mon 9:00 PM to Tue 1:00 AM)

- [ ] (M) Record the demo video under 3 minutes following the script in `brief.md` section 11. Done when: uploaded and the link works logged out.
- [ ] Go-to-market section final: buyer, pain, wedge, competitors (Harvey, Closure, Longeye, Maltego), $150 per investigator per month. Done when: in README.
- [ ] Final check of every rule in `brief.md` section 5. Done when: each row is true in the repo.
- [ ] (M) Submit through the organisers' channel with repo link, video link and anything else they asked for. Done when: submission confirmed, before 1:00 AM Tuesday if possible and no later than 4:30 AM.

**Gate 9:** submitted.

---

## Phase 10: Optional, only after submission is safe

- [ ] (M) X article built around the results table and the FTX as-of demo ($50 prize). Posting is Monarch's call.
- [ ] One small SelfGraph fix as a PR to hydra-db/selfgraph ($50 OSS prize), following their CONTRIBUTING.md (an approved issue first). Opening the PR is Monarch's call.
- [ ] `make eval N=all` if spare quota appears. Done when: full-set table added to README as a second table.
