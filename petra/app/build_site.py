"""Inline the scored answers and the ingest summary into site/index.html. No LLM calls.

Scores are recomputed with petra/eval/score.py, the same way results/results.md is built.
"""
from __future__ import annotations

import json

from petra import config
from petra.eval.report import load

RUN = "test_groq-openai-gpt-oss-120b"


def main() -> None:
    d = config.RESULTS_DIR / "answers" / RUN
    base, hyb = load(d, "baseline"), load(d, "hybrid")
    cases = []
    for qid in sorted(set(base) & set(hyb)):
        h, b = hyb[qid], base[qid]
        cases.append({
            "id": qid, "type": h["question_type"].replace("_query", ""), "q": h["question"], "gold": h["gold"],
            "h": h["text"], "hs": h["strict"], "b": b["text"], "bs": b["strict"],
            "path": [{"k": p["kind"], "id": p["id"], "l": p["label"]} for p in h["path"]],
            "src": [{"pub": s["publisher"], "date": (s["date"] or "")[:10], "title": s["title"], "url": s["url"],
                     "text": s["text"][:420]} for s in h["sources"]],
        })
    summary = json.loads((config.RESULTS_DIR / "ingest_summary.json").read_text(encoding="utf-8"))
    data = {"model": next(iter(hyb.values()))["model"], "cases": cases, "graph": summary["graph"],
            "first_insert_min": summary.get("first_insert_total_min")}
    page = config.ROOT / "site" / "index.html"
    html = page.read_text(encoding="utf-8")
    start, end = "<script id=\"petra-data\">", "</script><!--/petra-data-->"
    i, j = html.index(start) + len(start), html.index(end)
    page.write_text(html[:i] + "window.PETRA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";" + html[j:],
                    encoding="utf-8")
    print(f"{page}: {len(cases)} cases")


if __name__ == "__main__":
    main()
