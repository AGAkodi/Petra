"""Scoring. Strict normalised match (what we lead with) and the official MultiHop-RAG metric.

Official metric, copied in behaviour from yixuantt/MultiHop-RAG qa_evaluate.py: a prediction is
correct when the lowercased, whitespace-split token sets of prediction and gold intersect at all.
It is lenient ("No, Google did" matches gold "no"; any shared word counts).
"""
from __future__ import annotations

import re
import string
import unicodedata

_ARTICLES = re.compile(r"\b(a|an|the)\b")
# Models often write typographic dashes and quotes ("Bankman\u2011Fried"); NFKC does not fold them,
# so they are dropped with the ASCII punctuation they stand for.
_PUNCT = str.maketrans("", "", string.punctuation + "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"
                       "\u2018\u2019\u201c\u201d")


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").lower().translate(_PUNCT)
    t = _ARTICLES.sub(" ", t)
    return " ".join(t.split())


def strict_match(prediction: str, gold: str) -> bool:
    return normalize(prediction) == normalize(gold)


def official_match(prediction: str, gold: str) -> bool:
    """qa_evaluate.has_intersection(prediction.lower(), gold.lower())."""
    return bool(set(prediction.lower().split()) & set(gold.lower().split()))
