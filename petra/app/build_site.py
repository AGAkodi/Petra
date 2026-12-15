"""Write site/data.js from saved answers and the ingest summary. No LLM calls."""
from __future__ import annotations

import json

from petra import config

RUN = "test_groq-openai-gpt-oss-120b"


def main() -> None:
    d = config.RESULTS_DIR / "answers" / RUN
    rows = {}
    for sysname in ("baseline", "hybrid"):
        for line in (d / f"{sysname}.jsonl").open(encoding="utf-8"):
            r = json.loads(line)
            rows.setdefault(r["id"], {})[sysname] = r
    cases = []
    for qid, pair in sorted(rows.items()):
        if len(pair) < 2:
            continue
        h, b = pair["hybrid"], pair["baseline"]
        cases.append({
            "id": qid, "type": h["question_type"].replace("_query", ""), "q": h["question"], "gold": h["gold"],
            "h": h["text"], "hs": h["strict"], "b": b["text"], "bs": b["strict"],
            "path": [{"k": p["kind"], "id": p["id"], "l": p["label"]} for p in h["path"]],
            "src": [{"pub": s["publisher"], "date": (s["date"] or "")[:10], "title": s["title"], "url": s["url"],
                     "text": s["text"][:420]} for s in h["sources"]],
        })
    summary = json.loads((config.RESULTS_DIR / "ingest_summary.json").read_text(encoding="utf-8"))
    data = {"model": next(iter(rows.values()))["hybrid"]["model"], "cases": cases, "graph": summary["graph"],
            "first_insert_min": summary.get("first_insert_total_min")}
    out = config.ROOT / "site" / "data.js"
    out.write_text("window.PETRA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    page = config.ROOT / "site" / "index.html"
    html = page.read_text(encoding="utf-8")
    start, end = "<script id=\"petra-data\">", "</script><!--/petra-data-->"
    i, j = html.index(start) + len(start), html.index(end)
    page.write_text(html[:i] + "window.PETRA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";" + html[j:],
                    encoding="utf-8")
    print(f"{out} and {page}: {len(cases)} cases")


if __name__ == "__main__":
    main()
