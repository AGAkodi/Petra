# Petra demo script (about 1 min 50 s)

Screen: https://agakodi.github.io/Petra/ in a browser, full width. Spoken text is about 280 words.

---

**0:00 to 0:15 · Hero** (page top, cursor on the verdict line)

> This is Petra, a case board for investigators, built on HydraDB with SelfGraph.
> The question we set out to prove: can a graph of who published what, and when, beat vector RAG on multi-hop news questions?
> On MultiHop-RAG, it does: 57 percent against 43, on 49 held-out test questions.

**0:15 to 0:40 · How it works** (scroll to How it works)

> SelfGraph turned all 609 benchmark articles into a graph inside HydraDB: 30,102 entities, 49 publishers, 64,183 evidence links, with zero LLM calls, because extraction is local spaCy.
> When a question names publishers, Petra reads the Publisher-PUBLISHED-Article edges with one Cypher query, takes the best passage from each named publisher's own articles, and orders the evidence by publication date.

**0:40 to 1:05 · Benchmark** (scroll to "Petra beats vector RAG", point at the chart)

> The comparison is strictly fair. Same 609 articles, same model, gpt-oss-120b at temperature zero, same prompt, same four passages under the same 1,024-token cap.
> The test split was seeded and committed before any system ran, and nothing was tuned on it.
> Petra fixed seven questions that RAG got wrong and lost none. That's an exact McNemar p of 0.016.
> The biggest gains are on comparison and temporal questions, the multi-hop ones.

**1:05 to 1:35 · Case board** (scroll to Case board, click "Petra fixed", open q2547)

> Here's one. Fortune reported Sam Bankman-Fried's alleged use of Caroline Ellison as a front, and TechCrunch reported his motives later.
> Vector RAG answered "Insufficient information". Petra answered "Yes", which is correct.
> Every answer shows its path: the publishers named in the question, the PUBLISHED edges with their dates, and the exact passages it read, linked to the source articles.

**1:35 to 1:50 · Honest limits and close** (scroll to "What this does and does not show")

> The limits are on the page too: 49 questions, capped by Groq's free tier, and SelfGraph's own retrieve was too slow on this laptop, so Petra reads the graph with Cypher.
> Every number reruns from saved answers with one command. The code is on GitHub.

---

## Checklist before recording

- Open the live page, not the local file, so the favicon and fonts load.
- Pre-scroll once so the fonts are cached, then reload to the top.
- In the case board, "Petra fixed" then `q2547` is the FTX example (7th in the list).
- Keep the cursor still while speaking the numbers.

## Facts used, and where they come from

| Claim | Source |
|---|---|
| 28/49 (57.1%) vs 21/49 (42.9%) strict, 7 fixed 0 lost, p = 0.016 | `results/results.md` |
| 609 articles, 30,102 entities, 49 publishers, 64,183 evidence links, 0 LLM calls | `results/ingest_summary.json` |
| Same model, prompt, 4 passages, 1,024-token cap | `petra/prompt.py`, `petra/baseline/answer.py`, `petra/graph/answer.py` |
| Seeded split committed before runs | `data/splits/test.json`, commit 5e1a1ad |
| q2547: gold Yes, Petra Yes, RAG "Insufficient information" | `results/answers/test_groq-openai-gpt-oss-120b/` |
| Stopped at 49 by Groq's 100 requests/day limit; SelfGraph retrieve ~254 s per question | README caveats |
