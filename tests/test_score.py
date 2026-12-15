from petra.eval.score import normalize, official_match, strict_match


def test_normalize():
    assert normalize("  The Sam Bankman-Fried. ") == "sam bankmanfried"
    assert normalize("Insufficient information.") == "insufficient information"


def test_strict():
    assert strict_match("Yes", "yes")
    assert strict_match("no.", "No")
    assert strict_match("Sam Bankman-Fried", "sam bankman-fried")
    assert strict_match("Insufficient information", "Insufficient information.")
    assert not strict_match("Yes, it did", "Yes")
    assert not strict_match("Google LLC", "Google")


def test_official_is_token_intersection():
    # behaviour of MultiHop-RAG qa_evaluate.has_intersection on lowercased text
    assert official_match("Yes, it did", "Yes") is False  # "yes," != "yes" after split
    assert official_match("yes it did", "Yes")
    assert official_match("Google LLC", "Google")
    assert official_match("Sam Altman", "Sam Bankman-Fried")  # shares "sam": lenient by design
    assert not official_match("No", "Yes")


def test_strict_folds_typographic_dashes_and_quotes():
    # models write U+2011 non-breaking hyphens; the gold uses an ASCII hyphen
    assert strict_match("Sam Bankman‑Fried", "Sam Bankman-Fried")
    assert strict_match("Sam Bankman–Fried", "Sam Bankman-Fried")
    assert strict_match("“Yes”", "Yes")
    assert not strict_match("Sam Bankman‑Fried", "Sam Altman")
