# Results: `test_groq-openai-gpt-oss-120b`

Model: `groq/openai/gpt-oss-120b` (temperature 0, reasoning low), same prompt, same 4 passages / 1,024-token cap for both systems. Paired questions: **40** (test split, stratified head).

## Strict match

| System | comparison | inference | null | temporal | overall (95% CI) |
|---|---|---|---|---|---|
| baseline | 1/13 (0.08) | 8/13 (0.62) | 5/5 (1.00) | 1/9 (0.11) | 15/40 = 0.375 (0.24-0.53) |
| hybrid | 4/13 (0.31) | 9/13 (0.69) | 5/5 (1.00) | 4/9 (0.44) | 22/40 = 0.550 (0.40-0.69) |

McNemar (exact, two-sided): hybrid right / baseline wrong = 7, baseline right / hybrid wrong = 0, p = 0.016

## Official match

| System | comparison | inference | null | temporal | overall (95% CI) |
|---|---|---|---|---|---|
| baseline | 1/13 (0.08) | 12/13 (0.92) | 5/5 (1.00) | 1/9 (0.11) | 19/40 = 0.475 (0.33-0.63) |
| hybrid | 4/13 (0.31) | 13/13 (1.00) | 5/5 (1.00) | 4/9 (0.44) | 26/40 = 0.650 (0.50-0.78) |

McNemar (exact, two-sided): hybrid right / baseline wrong = 7, baseline right / hybrid wrong = 0, p = 0.016

## Cost and latency (mean per question)

| System | prompt tok | completion tok | retrieval ms | LLM ms |
|---|---|---|---|---|
| baseline | 1210 | 38 | 97 | 767 |
| hybrid | 1205 | 48 | 143 | 1411 |

hybrid: 40/40 answers carry a graph path or are abstentions.
