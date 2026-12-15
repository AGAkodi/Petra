"""Rebuild results/results.md from saved answers. No LLM calls."""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from petra import config

TYPES = ["comparison_query", "inference_query", "null_query", "temporal_query"]


def load(run_dir: Path, system: str) -> dict[str, dict]:
    f = run_dir / f"{system}.jsonl"
    rows = {}
    if f.exists():
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            rows[r["id"]] = r
    return rows


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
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


def table(systems: dict[str, dict[str, dict]], ids: list[str], metric: str) -> list[str]:
    lines = ["| System | " + " | ".join(t.replace("_query", "") for t in TYPES) + " | overall (95% CI) |",
             "|---|" + "---|" * len(TYPES) + "---|"]
    for name, rows in systems.items():
        cells = []
        for t in TYPES:
            sub = [rows[i][metric] for i in ids if rows[i]["question_type"] == t]
            cells.append(f"{sum(sub)}/{len(sub)} ({sum(sub) / max(len(sub), 1):.2f})")
        k = sum(rows[i][metric] for i in ids)
        lo, hi = wilson(k, len(ids))
        cells.append(f"{k}/{len(ids)} = {k / len(ids):.3f} ({lo:.2f}-{hi:.2f})")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return lines


def build(run_id: str, a: str = "baseline", b: str = "hybrid") -> str:
    run_dir = config.RESULTS_DIR / "answers" / run_id
    sa, sb = load(run_dir, a), load(run_dir, b)
    ids = sorted(set(sa) & set(sb))
    out = [f"# Results: `{run_id}`", "",
           f"Model: `{next(iter(sa.values()))['model'] if sa else '?'}` (temperature 0, reasoning low), "
           f"same prompt, same 4 passages / 1,024-token cap for both systems. "
           f"Paired questions: **{len(ids)}** (test split, stratified head).", ""]
    for metric in ("strict", "official"):
        out += [f"## {metric.capitalize()} match", ""] + table({a: sa, b: sb}, ids, metric) + [""]
        only_a = sum(1 for i in ids if sa[i][metric] and not sb[i][metric])
        only_b = sum(1 for i in ids if sb[i][metric] and not sa[i][metric])
        out += [f"McNemar (exact, two-sided): {b} right / {a} wrong = {only_b}, "
                f"{a} right / {b} wrong = {only_a}, p = {mcnemar_exact(only_a, only_b):.3f}", ""]
    tok = defaultdict(list)
    for name, rows in ((a, sa), (b, sb)):
        for i in ids:
            r = rows[i]
            tok[name].append((r["prompt_tokens"], r["completion_tokens"], r["retrieval_ms"], r["llm_ms"]))
    out += ["## Cost and latency (mean per question)", "", "| System | prompt tok | completion tok | retrieval ms | LLM ms |",
            "|---|---|---|---|---|"]
    for name, v in tok.items():
        m = [sum(x[j] for x in v) / len(v) for j in range(4)]
        out.append(f"| {name} | {m[0]:.0f} | {m[1]:.0f} | {m[2]:.0f} | {m[3]:.0f} |")
    paths = sum(1 for i in ids if sb[i].get("path") or sb[i].get("abstained"))
    out += ["", f"{b}: {paths}/{len(ids)} answers carry a graph path or are abstentions.", ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default=None)
    args = ap.parse_args()
    run_id = args.run_id or f"test_{config.LLM_MODEL.replace('/', '-')}"
    text = build(run_id)
    (config.RESULTS_DIR / "results.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
