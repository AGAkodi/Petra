# Results: `test_groq-openai-gpt-oss-120b`

Model `groq/openai/gpt-oss-120b`, temperature 0, reasoning low. Same prompt, same 4 passages and 1,024-token cap for every system. Questions answered by every system listed: **49**.

Scores are recomputed from the saved answer text by `petra/eval/score.py` when this file is built.

## Strict match (exact after normalising)

| System | comparison | inference | null | temporal | overall (95% Wilson CI) |
|---|---|---|---|---|---|
| baseline | 1/14 | 12/15 | 7/7 | 1/13 | 21/49 = 0.429 (0.30-0.57) |
| hybrid | 4/14 | 13/15 | 7/7 | 4/13 | 28/49 = 0.571 (0.43-0.70) |

McNemar (exact, two-sided), hybrid vs baseline: hybrid right and baseline wrong = 7, baseline right and hybrid wrong = 0, p = 0.016

## Official MultiHop-RAG metric (any shared word, lenient)

| System | comparison | inference | null | temporal | overall (95% Wilson CI) |
|---|---|---|---|---|---|
| baseline | 1/14 | 14/15 | 7/7 | 1/13 | 23/49 = 0.469 (0.34-0.61) |
| hybrid | 4/14 | 15/15 | 7/7 | 4/13 | 30/49 = 0.612 (0.47-0.74) |

McNemar (exact, two-sided), hybrid vs baseline: hybrid right and baseline wrong = 7, baseline right and hybrid wrong = 0, p = 0.016

## Cost and latency per question

| System | prompt tok | completion tok | retrieval ms (mean) | LLM ms (mean) | LLM ms p50 / p95 | cost at list price | abstained |
|---|---|---|---|---|---|---|---|
| baseline | 1210 | 38 | 126 | 844 | 708 / 1709 | $0.000204 | 31/49 |
| hybrid | 1206 | 49 | 150 | 1321 | 794 / 1643 | $0.000210 | 24/49 |

The runs used free tiers (cost $0). List price: $0.15 per M input and $0.60 per M output tokens (litellm 1.113.4 price table, read 2026-12-14). LLM ms is the provider call only; time spent waiting on the rate limiter is excluded. Graph build cost and time are separate: see `results/ingest_summary.json` (0 LLM calls).

hybrid: 46/49 answers include at least one Publisher -[PUBLISHED]-> Article edge in their path; every answer lists its passages.
