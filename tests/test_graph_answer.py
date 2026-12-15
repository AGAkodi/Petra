from petra.eval.report import mcnemar_exact, wilson
from petra.graph.answer import aliases


def test_aliases_short_forms():
    assert "cnbc" in aliases("Cnbc | World Business News Leader")
    assert "verge" in aliases("The Verge") and "the verge" in aliases("The Verge")
    assert "the independent" in aliases("The Independent - Life and Style")


def test_mcnemar_and_wilson():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(0, 6) < 0.05
    lo, hi = wilson(20, 40)
    assert lo < 0.5 < hi
