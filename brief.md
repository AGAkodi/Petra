# Project brief: Petra, a time-aware case board on HydraDB

Name: Petra.

Entry for **Prove It: the HydraDB Hackathon**. Runs Dec 13 to Dec 15, 2026, 9 AM IST.
Hard deadline: **Tuesday Dec 15, 4:30 AM Lagos** (03:30 UTC). Target submission: **1:00 AM Tuesday Lagos**.

This file is the single source of truth for what we're building and why. `todo.md` turns it into steps. `CLAUDE.md` tells Claude Code how to work in the repo.

---

## 1. One-line pitch

A case board for investigators that knows when each fact became true, who said it, and what changed since the last briefing, with every answer showing its graph path and its source documents.

## 2. The problem

Investigators (fraud teams, compliance and private investigation firms, investigative journalists, OSINT analysts, and eventually police detectives) work cases made of hundreds of documents from many sources written at different times. Their core questions are rarely "find me the passage about X". They are:

- Who reported this first, and did a later source contradict it?
- What did we know on Nov 1, before the collapse?
- What changed since Monday's briefing?
- Which outlet or witness said this, and where exactly?
- Is there actually enough in the file to answer this, or are we guessing?

Vector RAG finds the passage that looks most similar to the question. It has no idea of time order, of who said what, or of when a claim was replaced by a newer one, and it rarely says "not enough information". On the MultiHop-RAG benchmark, plain vector RAG scores about 31% on temporal questions (RAG vs. GraphRAG, 2025). That gap is the problem we attack.

Supporting pain point for the pitch: a Cellebrite survey cited by Axios found nearly 70% of investigators lack time to review all the digital data in their cases.

## 3. The solution

Petra turns a case's documents into a versioned graph:

- Article / Document nodes carrying publisher, date, title, URL and category.
- Publisher nodes, so "according to TechCrunch" is a graph lookup, not a text match.
- Entities (people, organisations, places) and relations extracted by SelfGraph, each with source evidence and an event time.
- Source passages (chunks) linked to their document, returned with every answer.

At question time it:

1. Parses the question for named publishers, time words (before, after, first, earlier, later, on date X) and entity names, without using the benchmark's own question-type label.
2. Pulls the right documents and passages through the graph: by publisher, by date window, by entity neighbourhood.
3. Orders the evidence by date when the question is about time.
4. Checks whether the graph can actually answer (SelfGraph `check_answerable` plus our own rule checks) and abstains with "Insufficient information." when it can't.
5. Calls the LLM with a fixed one-line answer format.
6. Returns the answer, the graph path (publisher → article → date → claim) and the source passages with URLs.

Product features shown in the demo:

- **As of**: read the case as it stood on a past date (SelfGraph `as_of` / `known_at`).
- **What changed**: list what was added, revised or retired between two dates (SelfGraph `diff`).
- **Every claim sourced**: click any claim to see the passage, outlet, date and URL.
- **Honest abstention**: says when the file doesn't support an answer.

## 4. Who it's for and the business case

Buyer for the pitch: small investigation units and private investigation or compliance firms with 5 to 50 investigators, who don't buy Harvey or Palantir.

| Segment | What they use and pay today | Our read |
|---|---|---|
| Police detectives | Closure (Anchorage approved $375,000 over five years). Longeye in two US departments. | Real budgets, slow procurement, heavy bias and accountability scrutiny. Good story, hard first customer. |
| Litigation and internal investigations | Harvey fact graph (Nov 2026, early access): entities, timelines, sources, contradiction flags. | Closest competitor, huge distribution. Don't pitch against law firms. |
| OSINT and security analysts | Maltego, €3,000 a year (Entry) to €7,500 (Professional, up to 5 users). i2 Analyst's Notebook. | Pay for link analysis on structured data. Document-to-timeline is a gap. |
| Investigative journalists | Aleph Pro (free for nonprofit journalists), ICIJ Datashare (free). | Great users, weak buyers. Use them for the demo story, not revenue. |

Wedge: "What did we know on date X?" (`as_of`) and "What changed since the last briefing?" (`diff`), with every claim tied to a source line. Vector search can't do the first two.

Price to say out loud: $150 per investigator per month (our suggestion, below Maltego Professional per seat).

Ethics line for the README and video: the tool surfaces evidence for a human to check. It never ranks suspects or makes accusations.

## 5. Hackathon rules we must meet

From the organisers' post (Monarch pasted it on Dec 13):

| Rule | How we meet it |
|---|---|
| Build on HydraDB as the graph DB | HydraDB 0.5.0 runs locally in Docker. SelfGraph writes into it through `HydraDBStore`. Our Cypher lookups run on HydraDB over Bolt. |
| SelfGraph turns text into the graph | Every article goes in through `graph.insert.text(...)` with `source_id`, `event_time` and `metadata`. Publisher and article structure goes in through `graph.insert.facts(...)`. |
| Pick an industry | Investigations (news and intel). |
| Public benchmark with real documents, gold answers and an official test split | MultiHop-RAG (609 real news articles, 2,556 questions with gold answers). It has no official split, so we use a seeded held-out test sample and ask the organisers whether that counts. See section 8. |
| Beat vector RAG on the same text with the same LLM | Same 609 articles, same LLM, same prompt, same answer format, same context budget for both systems. |
| Report accuracy, cost and latency per question | `results/results.md` table: accuracy per question type, tokens, cost at free price and list price, and latency per question. |
| `make eval` reruns every number | One command rebuilds what's missing, runs both systems, scores and writes the table. |
| Every answer shows its path and sources | Every answer object carries `path` and `sources`. The case board shows both. |
| Judging: engineering and go-to-market, equal weight | Engineering: fair baseline, ablation, rerunnable numbers. Go-to-market: section 4, in the README and video. |

Not confirmed yet (ask in the organisers' Discord): whether MultiHop-RAG counts given no official split, what exactly gets submitted (repo, form, video, length limits), and whether a demo video is required. The August "Hack Hydra" event needed a fresh repo, an open-source licence and a demo video under 3 minutes, so we plan for the same.

Prizes: 1st $500, 2nd $250, 3rd $150, plus $50 for a SelfGraph OSS contribution and $50 for the best X article.

## 6. Architecture

```
                 MultiHop-RAG corpus (609 articles)          FTX demo docs (if needed)
                               │                                        │
                       data loader + seeded splits                      │
                 ┌─────────────┴──────────────┐                         │
                 ▼                            ▼                         ▼
     Vector baseline index            SelfGraph ingest (spaCy) ──► HydraDB (Docker, Bolt :7687)
  (256-token chunks + header,      insert.text per article             ▲
   bge-small embeddings, local)    insert.facts: Article, Publisher    │
                 │                            │                        │ Cypher lookups
                 ▼                            ▼                        │
        baseline.answer(q)            graph.answer(q) ─────────────────┘
                 │                            │
                 └──────────► same LLM, same prompt, same format ◄──────┘
                                         │
                       eval harness: scores, CIs, McNemar, cost, latency
                                         │
                             results/results.md  +  case board UI
```

Both systems implement one interface:

```python
answer(question: str, as_of: str | None = None) -> Answer
# Answer: text, path: list[PathStep], sources: list[Source],
#         prompt_tokens, completion_tokens, retrieval_ms, llm_ms, abstained: bool
```

### 6.1 Ingest

- Load `corpus` and `MultiHopRAG` from Hugging Face `yixuantt/MultiHopRAG`. Fields we rely on: corpus `title`, `body`, `source` (publisher), `published_at`, `url`, `category`, `author`; queries `query`, `answer`, `question_type`, `evidence_list`. Confirm the exact names on first load and fix the loader if they differ.
- For each article:
  - `graph.insert.text(body, source_id=url, event_time=published_at, metadata={title, publisher, category, author})`
  - `graph.insert.facts(...)` adding an Article entity and a Publisher entity linked by a published relation with `event_time=published_at`, and the publication date as a property.
- Extraction is spaCy (`extraction="spacy"`, needs the `ner` extra and `en_core_web_sm`). No LLM calls at ingest, so ingest costs $0.
- Log seconds per article and total ingest time. Report build cost and time separately from per-question cost.

### 6.2 Graph query and answer

1. Question parser (deterministic): match publisher names against the corpus publisher list (with simple aliases), detect time words and explicit dates, pull capitalised entity names. Never read `question_type` at inference time.
2. Candidate documents:
   - Named publishers: their articles through a Cypher query on HydraDB, optionally inside a date window.
   - Entities: SelfGraph `retrieve(query, budget_tokens=..., as_of=...)` for the entity walk and its passages.
   - Hybrid safety net: the same local embedder ranks passages inside the candidate set, and a small vector top-k is merged in so inference questions don't fall behind the baseline.
3. Context build under the same ~1,000-token cap as the baseline. Each passage is prefixed with `[publisher | date | title]`. For temporal questions, passages are sorted by date.
4. Abstention: `graph.check_answerable(question)` plus our rules (a named publisher with no matching article, or no passage above a similarity threshold tuned on dev). If triggered, answer "Insufficient information." without an LLM call, or pass a flag to the prompt (decide on dev).
5. LLM call with the shared prompt and one-line answer format.
6. Build `path` from the graph records used (publisher → article → date → passage id) and `sources` from the passages (URL, title, publisher, date, text).

### 6.3 Vector RAG baseline (the fair one)

- 256-token chunks, each with a header line: title, publisher, date. Without the header the baseline can't do temporal questions and judges will call it rigged.
- Embeddings: `BAAI/bge-small-en-v1.5` via sentence-transformers, local and free.
- Top 4 chunks, so roughly the same ~1,000-token context as the graph side.
- Same LLM, same prompt, same answer format, same temperature, same reasoning setting.

### 6.4 Eval harness

- Seeded splits committed to the repo: 60 dev questions for tuning, 300 test questions for the score, stratified by type (about 96 inference, 100 comparison, 68 temporal, 36 null). No overlap, and nothing on the test set is ever used for tuning.
- Scoring, two ways: strict match after normalising (lowercase, strip punctuation and articles), which we lead with, and the official MultiHop-RAG `qa_evaluate.py` word-overlap metric, which is lenient.
- Stats: accuracy per type and overall, 95% bootstrap interval per system, paired McNemar test between systems.
- Ablation: vector only, graph only, hybrid.
- Per question: prompt and completion tokens, retrieval ms, LLM ms, total ms. Cost per question at the free price ($0) and at the provider's list price (read from the provider's pricing page and stored in config with the date read).
- Every answer is written to `results/answers/<run>/<system>.jsonl` as it arrives, so a rate-limit stop resumes where it left off.
- `make eval` (N=300 default) and `make eval N=all` for anyone with more quota.

### 6.5 Case board UI

One page, Streamlit or a single HTML file served by a tiny API. No accounts, no upload, no deploy needed.

- Question box and answer card with the graph path and the source passages (click opens the URL).
- Timeline of documents and claims for the case.
- People and organisations list with links between them.
- "As of" date picker that re-reads the graph at that date.
- "What changed between A and B" panel from `graph.diff`.
- Three rehearsed demo questions that work every time.

## 7. How HydraDB and SelfGraph are integrated

Confirmed from the READMEs on Dec 13, 2026:

- HydraDB 0.5.0 Docker image `ghcr.io/hydra-db/hydradb`, entrypoint `graph-node`, local directory store (`CLOUD_PROVIDER=local`), Bolt on 7687, HTTP on 8443, admin on 9090 (`/readyz`). Token file mounted read-only. Pin the image to `0.5.0`, not `latest`.
- On Linux, `sudo chown -R 10001:10001 .hydradb/store .hydradb/auth-token` before starting, or the node exits with Permission denied. Don't use `--user`.
- A node killed mid-write may refuse later writes in 0.5.0. Stop it with `docker stop -t 60 hydradb`. If writes fail after a crash, wipe `.hydradb/store` and re-ingest.
- HydraDB accepts a subset of OpenCypher (typed relationships, bounded variable-length paths, property and label predicates, ordering, aggregation, `OPTIONAL MATCH`, `UNION`, batched `UNWIND`). Check `cypher-compat.md` in the HydraDB repo before writing a complex query.
- SelfGraph store: `HydraDBStore("bolt://127.0.0.1:7687", auth=("neo4j", token))` (any non-empty user, token as password; the token can also be passed bare). Or set `SELFGRAPH_STORE=hydradb`, `SELFGRAPH_URI`, `SELFGRAPH_AUTH`.
- SelfGraph needs HydraDB 0.5.0 or newer.
- `pip install "selfgraph[ner]"` then `python -m spacy download en_core_web_sm`. Without a spaCy model, extraction silently falls back to regex (check `result.warnings` for `ner_extraction`).
- `insert.text(text, source_id=, event_time=, metadata=, chunking=)`. Chunks are 512 tokens with 64 overlap by default. Re-inserting identical text with the same `source_id`, `event_time` and metadata is a no-op, so ingest is resumable.
- `retrieve(query, depth=3, k=20, max_nodes=200, budget_tokens=3000, as_of=, known_at=, seeds=, numbered=, rerank=)` returns `context`, `context_records` (with `source_id` per record), `subgraph`, `seeds` and `reason`.
- `find_path(from_id, to_id, max_depth=4, as_of=...)`, `neighbors(...)`, `diff(since, until)`, `check_answerable(question)`.
- Optional `embedder=` object with an async `embed(texts)` method, and `seeds="embeddings"`, lets SelfGraph seed with our bge-small embedder.

Not confirmed, Claude Code must check in the SelfGraph source or docs before relying on them: the exact constructor keyword for pinning extraction (`extraction="spacy"` is documented on the graph constructor), how SelfGraph labels nodes and properties inside HydraDB (inspect with a Cypher `MATCH (n) RETURN labels(n), keys(n) LIMIT 25` after the first ingest), the return shape of `check_answerable` beyond `.missing`, and ingest speed per article on HydraDB.

If Monarch shares the HydraDB or SelfGraph repo link for a fork, use the upstream releases unless a fix we need only exists on main.

## 8. Benchmark protocol

- Dataset: MultiHop-RAG (COLM 2024), 609 news articles from Sep 26 to Dec 26, 2023, about 2,046 tokens each, 2,556 questions: 816 inference, 856 comparison, 583 temporal, 301 null. Licence ODC-BY.
- No official train/test split (Hugging Face lists one split called "train"). Other papers sample a test set (QCG-RAG used 500). We draw 60 dev and 300 test questions with a fixed seed, stratified by type, and commit the question ids.
- Ingest all 609 articles for both systems. Never load only the articles the sample needs: it removes distractors and breaks null questions.
- At 300 questions the margin is about ±5 points per system. The paired McNemar test is tighter. Lead with temporal and null results, where the expected gap is larger than the noise.
- What a credible result looks like (estimate, not measured): a hybrid that keeps vector-level inference scores and adds 15 to 25 points on temporal ends up about 5 to 8 points ahead overall.

Reference numbers (RAG vs. GraphRAG, 2025, Llama-3.1-8B, accuracy %):

| Method | Inference | Comparison | Temporal | Null | Overall |
|---|---|---|---|---|---|
| Vector RAG | 92.2 | 57.6 | 30.7 | 96.0 | 67.0 |
| KG triplets + text | 67.4 | 34.7 | 17.2 | 97.3 | 48.5 |
| Community graph, local | 86.9 | 60.6 | 50.6 | 80.1 | 69.0 |

The lesson: a graph that just stores triples loses badly. The win must come from dates, publishers, abstention and keeping source passages.

## 9. Models, free setup and budget ($0)

| Use | Provider | Model | Free limits (read Dec 13, 2026) | Catch |
|---|---|---|---|---|
| Scored run (recommended) | Cerebras trial | gpt-oss-120b | $5 one-time credit, 5 requests/min, 1M tokens/day | Needs a card on file to activate. Run uses about $0.40 of the credit. |
| Dev and live demo | Groq free plan | gpt-oss-120b (same model) | 30 req/min, 8K tokens/min, 200K tokens/day, 1K req/day | Too small for the scored run. |
| No-card fallback | Ollama, local | Llama 3.1 8B | None | 30 to 45 s per call on CPU, about 16 GB RAM to be comfortable. Score 200 questions instead of 300. |
| Embeddings | local | BAAI/bge-small-en-v1.5 | none | CPU is fine. |
| Graph extraction | local | spaCy en_core_web_sm | none | Can mislabel entities. |

Rules:

- One model per scored run, for both systems. If the scored run falls back to Ollama, both systems use Llama 3.1 8B and the README says so.
- gpt-oss reasoning set to low on both sides. Temperature 0.
- Budget per answer call: about 1,400 tokens (1,000 context, 150 prompt, up to 250 answer and reasoning). Scored run: 300 questions × 2 systems ≈ 600 calls ≈ 0.85M tokens, inside one Cerebras day, about 2 hours at 5 req/min. Start it by Monday 1 PM Lagos.
- Dev rounds on Groq: 60 questions × 2 systems ≈ 170K tokens, so about one round per Groq day. Use a tiny 10-question smoke set for most iterations.
- The litellm model strings (likely `cerebras/gpt-oss-120b`, `groq/openai/gpt-oss-120b`, `ollama/llama3.1:8b`) and the reasoning-effort parameter name must be confirmed against litellm and provider docs before the scored run.
- Unknown: whether Cerebras's daily cap resets at midnight UTC or rolls, and whether it accepts a Nigerian card.

## 10. FTX demo corpus

The demo case is the FTX / Sam Bankman-Fried fraud case: public record, settled outcomes (convicted on seven counts Nov 2023, sentenced to 25 years Mar 2024, conviction upheld on appeal June 12, 2026, Supreme Court petition filed around Sep 2026), and facts that changed over time, which shows off `as_of` and `diff`.

How it's gathered:

1. First, search the MultiHop-RAG corpus for "FTX" and "Bankman-Fried". Its window (Sep 26 to Dec 26, 2023) covers the trial and verdict. If it holds 10 or more relevant articles, the demo runs on the same data as the score, which is the strongest story.
2. If not, build `demo/ftx/` with 15 to 20 public documents, preferring primary sources: DOJ press releases (charges Dec 2022, verdict Nov 2023, sentencing Mar 2024), the SEC and CFTC complaint releases, the indictment from the DOJ or court site, the Second Circuit appeal decision (June 2026), and a few major-outlet reports for dated coverage.
3. Every document is recorded in `demo/ftx/sources.csv` with `doc_id, url, title, outlet, published_date, doc_type, retrieved_at`. Government documents can be stored in full. For news articles, commit only metadata and the fetch script, and keep the fetched text out of git (copyright).
4. Each claim is labelled alleged, testified or found by the court. Name only people with public court outcomes. No customers or private individuals.
5. Ingest into a separate HydraDB namespace or graph (for example `GRAPH_ID`/namespace `ftx`) so it never touches the benchmark graph. Confirm how SelfGraph selects a namespace (`SELFGRAPH_NAMESPACE`) before relying on it.

## 11. Repo deliverables

- Fresh public GitHub repo under AGAkodi, licence Apache-2.0 (matches SelfGraph).
- `README.md`: one-line pitch, results table with margins, the ablation, how to rerun (`make setup`, `make hydradb-up`, `make eval`), how HydraDB and SelfGraph are used, honest limits, go-to-market, ethics line.
- `results/results.md` and the per-question answer files.
- Demo video under 3 minutes (plan for it until the organisers say otherwise).
- Optional: X article built around the results table. Optional: one small SelfGraph bug fix PR for the $50 OSS prize (only if the main entry is done).

Demo video script, under 3 minutes:

- 20 s: the problem. A detective has 600 documents and asks what was known on a date.
- 40 s: the results table. Temporal and null gains, cost and latency per question.
- 80 s: the FTX board. Ask a before/after question, show path and sources, slide "as of" back to before the collapse, show "what changed".
- 30 s: who pays and the price.
- 10 s: `make eval` reruns everything.

## 12. Risks and what we do about them

| Risk | Mitigation |
|---|---|
| HydraDB + SelfGraph setup eats the day | Time-box setup to 2 hours. Gate: 20 articles ingested and queried back by 1 AM Monday, else ask in the organisers' Discord. |
| Naive graph loses to vector RAG (48.5 vs 67.0 in the study) | Hybrid design, keep vector passages, win on temporal, comparison and null. If dev temporal isn't clearly ahead by Monday 1 PM, cut to temporal and null paths only. |
| No official test split | Ask organisers tonight. Keep the held-out seeded protocol either way and explain it in the README. |
| Baseline looks weak | Give it dates and publishers in chunk headers, same budget and model, best common settings. |
| Rate limits or a dead key stall the scored run | Retries with backoff, rate limiter, answers saved per question, resume on restart. Start the run by Monday 1 PM. |
| 300 questions is noisy | Report CIs and McNemar. Lead with per-type results. `make eval N=all` for anyone with quota. |
| Score on news, demo on FTX | First README line names the shared skill: dated, attributed claims across sources. Run the demo on the benchmark corpus if it covers FTX. |
| Ethics questions about AI in policing | State plainly: surfaces evidence for a human, never ranks suspects. |
| Monarch has other builds this week (Chapter for Gnome Tavern targets Dec 16) | Plan assumes Prove It gets most of Monday. Scope cuts below are not optional. |

## 13. Scope

Keep:

- Loader, seeded dev/test splits.
- Vector baseline and graph pipeline behind one `answer()` interface.
- `make eval` with accuracy per type, CIs, McNemar, cost and latency per question, ablation.
- Path and sources on every answer.
- One-page FTX case board with timeline, entities, as-of picker, what-changed panel, sources on click.

Cut:

- Multiple industries, file upload, accounts, hosted SaaS, Kubernetes, TLS, MinIO, the TypeScript SDK.
- LLM extraction and `level="max"` (spaCy builds the graph for free).
- Paid API keys.
- A fancy front end.

## 14. What Monarch must provide

1. Register on Luma: https://luma.com/hlswhrnt
2. Ask the organisers (Discord): does MultiHop-RAG count without an official test split, and what exactly gets submitted (repo, form, video, limits)?
3. Free Groq account and API key (no card).
4. Cerebras trial account for the scored run, or decide on the Ollama fallback.
5. A new public GitHub repo under AGAkodi with Apache-2.0, made fresh for this hackathon. Share the link if you want Claude to work in it.
6. A machine with Docker and at least 8 GB RAM (16 GB for Ollama): laptop, GitHub Codespace or a small Linux VM.

## 15. Sources (read Dec 13, 2026)

- HydraDB: https://github.com/hydra-db/hydradb (README, Docker steps, USING-HYDRADB.md, cypher-compat.md)
- SelfGraph: https://github.com/hydra-db/selfgraph (README, docs/inserting.md, docs/retrieval.md, docs/backends.md, docs/install.md, docs/tiers.md)
- MultiHop-RAG: https://github.com/yixuantt/MultiHop-RAG and https://huggingface.co/datasets/yixuantt/MultiHopRAG, paper https://arxiv.org/abs/2401.15391
- RAG vs. GraphRAG: A Systematic Evaluation (2025), arXiv 2502.11371
- Plan and critique doc: https://claude.ai/artifact/2z1shoHyRWCjre7gUdmpHQ
