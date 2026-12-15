"""Rebuild results/results.md from saved answers. No LLM calls.

Scores are recomputed here from each saved answer text and its gold answer, so a fix to the scorer
applies to every saved run the same way. The `strict`/`official` fields stored at run time are ignored.

    python -m petra.eval.report                  # test split, model from LLM_MODEL
    python -m petra.eval.report --run-id test_groq-openai-gpt-oss-120b
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path

from petra import config
from petra.eval.score import official_match, strict_match
from petra.prompt import is_abstention

TYPES = ["comparison_query", "inference_query", "null_query", "temporal_query"]
SYSTEM_ORDER = ["baseline", "graph_only", "hybrid"]


def load(run_dir: Path, system: str) -> dict[str, dict]:
    f = run_dir / f"{system}.jsonl"
    rows = {}
    if f.exists():
        for line in f.open(encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            r["strict"] = strict_match(r["text"], r["gold"])
            r["official"] = official_match(r["text"], r["gold"])
            rows[r["id"]] = r
    return rows


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion (deterministic, unlike a bootstrap)."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value on the discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def pct(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(round(q * (len(s) - 1))))]


def table(systems: dict[str, dict[str, dict]], ids: list[str], metric: str) -> list[str]:
    lines = ["| System | " + " | ".join(t.replace("_query", "") for t in TYPES) + " | overall (95% Wilson CI) |",
             "|---|" + "---|" * len(TYPES) + "---|"]
    for name, rows in systems.items():
        cells = []
        for t in TYPES:
            sub = [rows[i][metric] for i in ids if rows[i]["question_type"] == t]
            cells.append(f"{sum(sub)}/{len(sub)}")
        k = sum(rows[i][metric] for i in ids)
        lo, hi = wilson(k, len(ids))
        cells.append(f"{k}/{len(ids)} = {k / len(ids):.3f} ({lo:.2f}-{hi:.2f})")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return lines


def build(run_id: str, a: str = "baseline", b: str = "hybrid") -> str:
    run_dir = config.RESULTS_DIR / "answers" / run_id
    systems = {s: load(run_dir, s) for s in SYSTEM_ORDER}
    systems = {s: rows for s, rows in systems.items() if rows}
    if a not in systems or b not in systems:
        raise SystemExit(f"{run_dir}: need saved answers for both {a} and {b}")
    ids = sorted(set.intersection(*(set(r) for r in systems.values())))
    model = next(iter(systems[a].values()))["model"]
    out = [f"# Results: `{run_id}`", "",
           f"Model `{model}`, temperature 0, reasoning low. Same prompt, same 4 passages and 1,024-token cap "
           f"for every system. Questions answered by every system listed: **{len(ids)}**.", "",
           "Scores are recomputed from the saved answer text by `petra/eval/score.py` when this file is built.", ""]
    for metric, title in (("strict", "Strict match (exact after normalising)"),
                          ("official", "Official MultiHop-RAG metric (any shared word, lenient)")):
        out += [f"## {title}", ""] + table(systems, ids, metric) + [""]
        sa, sb = systems[a], systems[b]
        only_a = sum(1 for i in ids if sa[i][metric] and not sb[i][metric])
        only_b = sum(1 for i in ids if sb[i][metric] and not sa[i][metric])
        out += [f"McNemar (exact, two-sided), {b} vs {a}: {b} right and {a} wrong = {only_b}, "
                f"{a} right and {b} wrong = {only_a}, p = {mcnemar_exact(only_a, only_b):.3f}", ""]

    price = config.PRICE_PER_M.get(model)
    out += ["## Cost and latency per question", "",
            "| System | prompt tok | completion tok | retrieval ms (mean) | LLM ms (mean) | LLM ms p50 / p95 "
            "| cost at list price | abstained |",
            "|---|---|---|---|---|---|---|---|"]
    for name, rows in systems.items():
        rs = [rows[i] for i in ids]
        pt = statistics.mean(r["prompt_tokens"] for r in rs)
        ct = statistics.mean(r["completion_tokens"] for r in rs)
        llm_ms = [r["llm_ms"] for r in rs]
        cost = f"${(pt * price[0] + ct * price[1]) / 1e6:.6f}" if price else "n/a"
        abst = sum(is_abstention(r["text"]) for r in rs)
        out.append(f"| {name} | {pt:.0f} | {ct:.0f} | {statistics.mean(r['retrieval_ms'] for r in rs):.0f} "
                   f"| {statistics.mean(llm_ms):.0f} | {pct(llm_ms, 0.5):.0f} / {pct(llm_ms, 0.95):.0f} "
                   f"| {cost} | {abst}/{len(rs)} |")
    out += ["", f"The runs used free tiers (cost $0). List price: {PRICE_NOTE(price)}. "
            "LLM ms is the provider call only; time spent waiting on the rate limiter is excluded. "
            "Graph build cost and time are separate: see `results/ingest_summary.json` (0 LLM calls).", ""]
    for name in systems:
        if name == a:
            continue
        rows = systems[name]
        with_path = sum(1 for i in ids if any(p["kind"] == "edge" for p in rows[i].get("path", [])))
        out.append(f"{name}: {with_path}/{len(ids)} answers include at least one Publisher -[PUBLISHED]-> Article "
                   f"edge in their path; every answer lists its passages.")
    out.append("")
    return "\n".join(out)


def PRICE_NOTE(price: tuple[float, float] | None) -> str:  # noqa: N802 - reads as a phrase in the f-string
    if not price:
        return "not known for this model"
    return f"${price[0]:.2f} per M input and ${price[1]:.2f} per M output tokens ({config.PRICE_READ})"


def main() -> None:
    from petra.eval.run import run_id as default_run_id

    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--split", default="test", choices=["dev", "test"])
    ap.add_argument("--out", default=str(config.RESULTS_DIR / "results.md"), help="where to write the table")
    args = ap.parse_args()
    rid = args.run_id or default_run_id(args.split)
    text = build(rid)
    Path(args.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
