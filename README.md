# Petra

A case board for investigators, built on **HydraDB** (graph database) with **SelfGraph** (text to graph).
Entry for the HydraDB "Prove It" hackathon. Case board: https://petra-hydra.vercel.app (mirror: https://agakodi.github.io/Petra/)

The skill it targets is the one investigators need most: dated, attributed claims across many sources.
Who published what, and when. The claim under test: answering multi-hop news questions through a graph
of publishers, articles and dates beats a fair vector RAG baseline that uses the same text, the same
LLM, the same prompt and the same context budget.

Every number below is rebuilt from saved answers in `results/answers/` by `make report`, with no LLM calls.

## Results

49 paired MultiHop-RAG test questions, `groq/openai/gpt-oss-120b`, temperature 0, reasoning low,
same prompt, same 4 passages, same 1,024-token cap. Full table: [`results/results.md`](results/results.md).

| System | comparison | inference | null | temporal | strict overall (95% CI) | official overall |
|---|---|---|---|---|---|---|
| vector RAG baseline | 1/14 | 12/15 | 7/7 | 1/13 | 21/49 = 0.429 (0.30-0.57) | 23/49 = 0.469 |
| **Petra (hybrid)** | 4/14 | 13/15 | 7/7 | 4/13 | **28/49 = 0.571** (0.43-0.70) | **30/49 = 0.612** |

- Petra answered 7 questions the baseline missed and lost none. Exact McNemar test: p = 0.016.
- Per-type cells are strict match. Strict means an exact match after lowercasing and removing punctuation
  and articles. The official MultiHop-RAG metric counts any shared word, which is lenient.
- Cost per question is about the same for both: 1,206 against 1,210 prompt tokens, 49 against 38
  completion tokens. At list price that is about $0.0002 a question either way. The runs themselves used
  a free tier, so they cost $0.
- Retrieval takes 150 ms against 126 ms (mean).
- 46 of Petra's 49 answers include a `Publisher -[PUBLISHED]-> Article` edge in their path. Every answer
  lists the passages it read.

**Read these numbers with the limits below.** 49 questions is a small sample.

## How it works

```
609 MultiHop-RAG articles
   ├─ SelfGraph insert.text + insert.facts (spaCy, no LLM) ──► HydraDB 0.5.0 (Docker, Bolt)
   │                                                               │ Cypher: Publisher -[PUBLISHED]-> Article
   └─ 256-token chunks + bge-small vectors (local) ──┐             │
                                                     ▼             ▼
                  baseline: top 4 by similarity     Petra: publishers named in the question
                                                     → their articles through the graph
                                                     → best passage from each, the rest by similarity
                                                     → ordered by publication date
                                                     ▼
                         same prompt (petra/prompt.py), same 1,024-token cap, same LLM
```

1. **Ingest.** Each article goes in with `graph.insert.text(body, source_id=url, event_time=published_at,
   metadata=...)`. Its publisher and article go in as entities, linked by a `PUBLISHED` relation at the
   publication time (`graph.insert.facts`). Extraction is local spaCy and embeddings are local, so the
   build made 0 LLM calls.
2. **The graph that SelfGraph built in HydraDB:** 609 articles, 49 publishers, 30,102 entities, 3,320 chunks,
   64,183 evidence links and 7,091 current relations (`results/ingest_summary.json`). The real schema, read
   back with Cypher, is in [`docs/graph-schema.md`](docs/graph-schema.md).
3. **Answering** (`petra/graph/answer.py`):
   - One Cypher query reads every `Publisher -[PUBLISHED]-> Article` edge from HydraDB.
   - Publishers named in the question are matched against the graph's publisher names.
   - For each named publisher, the best passage is taken only from that publisher's articles. This is the graph hop.
   - The remaining slots are filled with the best passages overall, using the same vectors as the baseline.
   - Passages are ordered by the date on the `PUBLISHED` edge.
   - The answer returns its path (`publisher -[PUBLISHED]-> article`, then passages) and its sources.

## Fairness rules followed

- **Same text:** both systems index all 609 articles. Neither sees only the articles a question needs.
- **Same model and settings:** one LLM and setting for both systems, through one cached client (`petra/llm.py`).
- **Same prompt:** one shared prompt and passage header `[publisher | date | title]` (`petra/prompt.py`), so
  the baseline sees publisher and date too.
- **Same budget:** 4 passages under the same 1,024-token cap.
- **Same split:** a seeded, type-stratified split, committed before any system ran and never edited (`data/splits/`).
- **No tuning on test:** Petra's code was written once, before its first test run, and has not changed since.
  No dev round was run for it either.
- **No label leakage:** the systems receive the question text only. The harness attaches `question_type` and
  the gold answer after answering, for scoring.

## Limits, stated plainly

- **Sample size and split.**
  - MultiHop-RAG has no official split, and the organisers accepted a seeded held-out split.
  - Ours has 60 dev and 300 test questions. This differs from the 200 tuning / 2,356 test split first described to them.
  - Only 49 test questions were scored. They are the stratified 40-question pick plus the next 9 test ids, where a
    300-question run stopped at Groq's free limit of 100 requests a day. The ids are listed in
    `results/scored_ids.json`.
  - The 95% intervals overlap. The paired McNemar test is the stronger evidence.
- **Both systems abstain too often.** "Insufficient information" is the answer on 31 of 49 baseline answers
  and 24 of 49 Petra answers, but only 7 of the 49 questions are null questions. Most misses on comparison
  and temporal questions are abstentions: the 4 passages do not hold both facts the question needs.
- **SelfGraph `retrieve` is not used for answering.** On the full graph it took about 254 s per question on
  this 8 GB laptop. Petra therefore reads the SelfGraph-built graph with direct Cypher instead.
  `as_of`, `diff` and `check_answerable` are not wired into answering.
- **Not built from the plan:**
  - No graph-only ablation run.
  - No live question box: the case board is a static page over the 49 saved answers.
  - No FTX as-of or what-changed panel.
- **Ingest time.** 388.8 min of first-insert time (38 s an article), on a laptop under memory pressure and
  across resumed runs. On an idle machine, the 20-article gate ran at 2.7 s an article.
- **One model, one provider.** The planned Cerebras scored run did not happen, so every number is from Groq.
- **Scorer fix (Dec 15).** The model writes "Bankman‑Fried" with a Unicode non-breaking hyphen, which the
  first strict scorer counted as wrong. Typographic dashes and quotes are now normalised (`petra/eval/score.py`,
  with a test). This added 4 correct answers to each system. The 7-to-0 difference and p = 0.016 did not change.

## Reproduce

```bash
make setup                 # venv (Python 3.11), deps, spaCy model
make hydradb-up            # HydraDB 0.5.0 in Docker, waits for READY
make data splits index     # MultiHop-RAG, frozen splits, baseline embeddings
make ingest                # SelfGraph ingest of the 609 articles (resumable, slow)
cp .env.example .env       # then set LLM_MODEL=groq/openai/gpt-oss-120b, GROQ_API_KEY, LLM_RPM, LLM_TPM
make eval                  # reruns the 49 scored questions on both systems -> results/rerun_test.md
make report                # results/results.md from the committed answers, no LLM calls
make demo                  # case board at http://127.0.0.1:8000
make test
```

- **What `make eval` does.** It answers the 49 scored questions (`results/scored_ids.json`) with the
  baseline and Petra into `results/answers/rerun_test/`, never reusing the committed answers, and writes
  `results/rerun_test.md` in the same format as `results/results.md`, so the two can be compared.
- **Time and keys.** 98 LLM calls, about 30 minutes on Groq's free tier. The only key is `GROQ_API_KEY`;
  HydraDB and the embeddings run locally. The one-time `make ingest` is the slow part (see Limits).
- **Cost of a rerun.** LLM calls are cached on disk (`cache/llm/`), so a second rerun on the same machine
  costs nothing. A rerun from the cache gave the same passages and the same answers for all 49, for both systems.
- **Running more questions.** `make eval N=300` runs the whole test split and needs more provider quota
  (about 600 requests for both systems).

## Repository

| Path | What it is |
|---|---|
| `petra/baseline/` | vector RAG baseline: chunking, index, answer |
| `petra/graph/` | SelfGraph store, ingest, Petra's graph-guided answer, schema inspection |
| `petra/eval/` | resumable eval harness, scorer, report |
| `petra/app/build_site.py`, `site/` | the case board page; Vercel redeploys `site/` on every push to `main` |
| `data/splits/` | frozen dev and test question ids |
| `results/` | saved answers, results table, ingest log and summary |
| `docs/` | graph schema, confirmed API notes, demo script |
| `demo/video/` | source of the demo film (HyperFrames; `npx hyperframes render` in that folder) |

## Who it is for

- **Buyer.** Small investigation and compliance teams of 5 to 50 investigators, who do not buy Palantir or
  Harvey. They are the buyer we pitch to.
- **Their question.** It is rarely "find the passage about X". It is "who reported this first", "what did we
  know on that date" and "what changed since the last briefing".
- **Price.** Our suggested price is $150 per investigator per month, below Maltego's per-seat Professional plan.
- **What the tool does.** It surfaces evidence for a human to check. It never ranks suspects or makes accusations.

## Licence

Apache-2.0 (`LICENSE`).
