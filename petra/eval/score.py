"""Scoring. Strict normalised match (what we lead with) and the official MultiHop-RAG metric.

Official metric, copied in behaviour from yixuantt/MultiHop-RAG qa_evaluate.py: a prediction is
correct when the lowercased, whitespace-split token sets of prediction and gold intersect at all.
It is lenient ("No, Google did" matches gold "no"; any shared word counts).
"""
from __future__ import annotations

import re
import string

_ARTICLES = re.compile(r"\b(a|an|the)\b")
_PUNCT = str.maketrans("", "", string.punctuation + "‘’“”")


def normalize(text: str) -> str:
    t = (text or "").lower().translate(_PUNCT)
    t = _ARTICLES.sub(" ", t)
    return " ".join(t.split())


def strict_match(prediction: str, gold: str) -> bool:
    return normalize(prediction) == normalize(gold)


def official_match(prediction: str, gold: str) -> bool:
    """qa_evaluate.has_intersection(prediction.lower(), gold.lower())."""
    return bool(set(prediction.lower().split()) & set(gold.lower().split()))
