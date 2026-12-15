# Results: `test_groq-openai-gpt-oss-120b`

Model: `groq/openai/gpt-oss-120b` (temperature 0, reasoning low), same prompt, same 4 passages / 1,024-token cap for both systems. Paired questions: **49** (test split, stratified head).

## Strict match

| System | comparison | inference | null | temporal | overall (95% CI) |
|---|---|---|---|---|---|
| baseline | 1/14 (0.07) | 8/15 (0.53) | 7/7 (1.00) | 1/13 (0.08) | 17/49 = 0.347 (0.23-0.49) |
| hybrid | 4/14 (0.29) | 9/15 (0.60) | 7/7 (1.00) | 4/13 (0.31) | 24/49 = 0.490 (0.36-0.63) |

McNemar (exact, two-sided): hybrid right / baseline wrong = 7, baseline right / hybrid wrong = 0, p = 0.016

## Official match

| System | comparison | inference | null | temporal | overall (95% CI) |
|---|---|---|---|---|---|
| baseline | 1/14 (0.07) | 14/15 (0.93) | 7/7 (1.00) | 1/13 (0.08) | 23/49 = 0.469 (0.34-0.61) |
| hybrid | 4/14 (0.29) | 15/15 (1.00) | 7/7 (1.00) | 4/13 (0.31) | 30/49 = 0.612 (0.47-0.74) |

McNemar (exact, two-sided): hybrid right / baseline wrong = 7, baseline right / hybrid wrong = 0, p = 0.016

## Cost and latency (mean per question)

| System | prompt tok | completion tok | retrieval ms | LLM ms |
|---|---|---|---|---|
| baseline | 1210 | 38 | 126 | 844 |
| hybrid | 1206 | 49 | 150 | 1321 |

hybrid: 49/49 answers carry a graph path or are abstentions.
