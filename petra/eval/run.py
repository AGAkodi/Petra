"""Run a system over a split. One JSON line per question, written as it arrives; resumes.

Only this harness reads gold labels (answer, question_type), and only after the system answered.
The systems receive the question text and nothing else.

    python -m petra.eval.run --system baseline --split dev --n 10
"""
from __future__ import annotations

import argparse
import importlib
import json
import logging
import re
import time
from pathlib import Path

from petra import config
from petra.data import load_split
from petra.eval.score import official_match, strict_match

log = logging.getLogger("petra.eval")

SYSTEMS = {
    "baseline": "petra.baseline.answer",
    "graph_only": "petra.graph.answer:graph_only",
    "hybrid": "petra.graph.answer:hybrid",
}


def load_system(name: str):
    target = SYSTEMS[name]
    mod, _, attr = target.partition(":")
    m = importlib.import_module(mod)
    return getattr(m, attr) if attr else m.answer


def warm_up(system: str) -> None:
    """Load the embedder and (for graph systems) open connections before any timing starts."""
    from petra.embed import embed_query

    embed_query("warm up")
    mod = importlib.import_module(SYSTEMS[system].partition(":")[0])
    if hasattr(mod, "warm_up"):
        mod.warm_up()


def run_id(split: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", config.LLM_MODEL.lower()).strip("-") or "nomodel"
    return f"{split}_{slug}"


def answers_path(rid: str, system: str) -> Path:
    return config.RESULTS_DIR / "answers" / rid / f"{system}.jsonl"


def done_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {json.loads(line)["id"] for line in path.open(encoding="utf-8") if line.strip()}


def load_questions(split: str, n: int | None, ids_file: str | None) -> list[dict]:
    """The split's questions, or exactly the ids listed in `ids_file` (JSON with an "ids" list)."""
    questions = load_split(split, None if ids_file else n)
    if ids_file:
        wanted = json.loads(Path(ids_file).read_text(encoding="utf-8"))["ids"]
        byid = {q["id"]: q for q in questions}
        missing = [i for i in wanted if i not in byid]
        if missing:
            raise SystemExit(f"{ids_file}: ids not in the {split} split: {missing[:5]}")
        questions = [byid[i] for i in wanted]
    return questions


def run(system: str, split: str, n: int | None, rid: str | None = None, ids_file: str | None = None) -> Path:
    rid = rid or run_id(split)
    path = answers_path(rid, system)
    path.parent.mkdir(parents=True, exist_ok=True)
    questions = load_questions(split, n, ids_file)
    done = done_ids(path)
    todo = [q for q in questions if q["id"] not in done]
    log.info("%s on %s (%d questions): %d done, %d to go -> %s", system, split, len(questions),
             len(done), len(todo), path)
    answer = load_system(system) if todo else None
    if todo:
        warm_up(system)  # one-off model loads are not per-question latency
    for i, q in enumerate(todo, 1):
        t0 = time.perf_counter()
        a = answer(q["query"])  # the question text only: no type, no gold
        total_ms = (time.perf_counter() - t0) * 1000
        row = {"id": q["id"], "system": system, "model": config.LLM_MODEL, "question": q["query"],
               **a.to_dict(), "total_ms": round(total_ms, 1),
               # labels attached by the harness after answering, for scoring only
               "question_type": q["question_type"], "gold": q["answer"]}
        row["strict"] = strict_match(a.text, q["answer"])
        row["official"] = official_match(a.text, q["answer"])
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        log.info("[%d/%d] %s %s | %s | gold=%s | %s %.0fms", i, len(todo), q["id"],
                 "OK " if row["strict"] else "x  ", a.text[:50], q["answer"][:30],
                 q["question_type"][:4], total_ms)
    return path


def summarize(path: Path, ids: set[str] | None = None) -> dict:
    rows = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
    if ids is not None:
        rows = [r for r in rows if r["id"] in ids]
    out: dict = {}
    for key in sorted({r["question_type"] for r in rows}) + ["overall"]:
        rs = rows if key == "overall" else [r for r in rows if r["question_type"] == key]
        n = len(rs)
        out[key] = {"n": n, "strict": sum(r["strict"] for r in rs) / n if n else 0.0,
                    "official": sum(r["official"] for r in rs) / n if n else 0.0,
                    "prompt_tokens": sum(r["prompt_tokens"] for r in rs) / n if n else 0.0,
                    "completion_tokens": sum(r["completion_tokens"] for r in rs) / n if n else 0.0,
                    "retrieval_ms": sum(r["retrieval_ms"] for r in rs) / n if n else 0.0,
                    "llm_ms": sum(r["llm_ms"] for r in rs) / n if n else 0.0}
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--system", default="baseline", choices=list(SYSTEMS) + ["all"])
    p.add_argument("--split", default="dev", choices=["dev", "test"])
    p.add_argument("--n", default=None, help="int, or 'all' for the whole split")
    p.add_argument("--run-id", default=None)
    p.add_argument("--ids", default=None, help="JSON file with an \"ids\" list: run exactly these questions")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    for noisy in ("LiteLLM", "httpx", "sentence_transformers"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    n = None if args.n in (None, "all") else int(args.n)
    systems = list(SYSTEMS) if args.system == "all" else [args.system]
    for s in systems:
        path = run(s, args.split, n, args.run_id, args.ids)
        ids = {q["id"] for q in load_questions(args.split, n, args.ids)}
        print(f"\n{s} ({path}):")
        for k, v in summarize(path, ids).items():
            print(f"  {k:18} n={v['n']:3d} strict={v['strict']:.2f} official={v['official']:.2f} "
                  f"tok={v['prompt_tokens']:.0f}+{v['completion_tokens']:.0f} "
                  f"retr={v['retrieval_ms']:.0f}ms llm={v['llm_ms']:.0f}ms")


if __name__ == "__main__":
    main()
