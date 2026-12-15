import json

from petra.data import load_corpus
from petra.eval.report import mcnemar_exact, wilson
from petra.eval.run import load_questions
from petra.graph import answer as graph_answer
from petra.graph.answer import aliases
from petra.prompt import is_abstention


def test_aliases_short_forms():
    assert "cnbc" in aliases("Cnbc | World Business News Leader")
    assert "verge" in aliases("The Verge") and "the verge" in aliases("The Verge")
    assert "the independent" in aliases("The Independent - Life and Style")


def test_every_corpus_publisher_is_found_by_its_own_name(monkeypatch):
    """Phase 5: publisher aliases built from the corpus names match each publisher's own name."""
    pubs = sorted({a["source"] for a in load_corpus()})
    alias_map: dict[str, set[str]] = {}
    for p in pubs:
        for a in aliases(p):
            alias_map.setdefault(a, set()).add(p)
    monkeypatch.setattr(graph_answer, "graph_map", lambda: ({}, {}, alias_map))
    for p in pubs:
        assert p in graph_answer.publishers_in(f"According to {p}, did it happen?"), p


def test_publishers_in_order_of_mention(monkeypatch):
    alias_map = {"techcrunch": {"TechCrunch"}, "fortune": {"Fortune"}}
    monkeypatch.setattr(graph_answer, "graph_map", lambda: ({}, {}, alias_map))
    q = "After the report by Fortune and the later one by TechCrunch, is the portrayal consistent?"
    assert graph_answer.publishers_in(q) == ["Fortune", "TechCrunch"]


def test_is_abstention():
    assert is_abstention("Insufficient information.") and is_abstention("insufficient information")
    assert not is_abstention("No") and not is_abstention("Insufficient information about Google")


def test_mcnemar_and_wilson():
    assert mcnemar_exact(0, 0) == 1.0
    assert abs(mcnemar_exact(0, 7) - 0.015625) < 1e-9
    lo, hi = wilson(20, 40)
    assert lo < 0.5 < hi


def test_scored_ids_file_selects_exactly_those_questions():
    spec = json.loads(open("results/scored_ids.json", encoding="utf-8").read())
    qs = load_questions("test", None, "results/scored_ids.json")
    assert [q["id"] for q in qs] == spec["ids"] and len(qs) == 49
