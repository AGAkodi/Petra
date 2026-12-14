"""Dataset shape, gold null answer, and frozen split checks (Phase 2 gate)."""
import json
from collections import Counter

import pytest

from petra import config
from petra.data import (DEV_FILE, TEST_FILE, allocate, load_corpus, load_queries, load_split,
                        make_splits, query_hash, questions_by_id)

TYPES = {"inference_query": 816, "comparison_query": 856, "temporal_query": 583, "null_query": 301}


def test_counts():
    assert len(load_corpus()) == 609
    assert len(load_queries()) == 2556


def test_field_names():
    assert set(load_corpus()[0]) == {"title", "body", "source", "published_at", "url", "category", "author"}
    assert set(load_queries()[0]) == {"query", "answer", "question_type", "evidence_list"}


def test_question_types():
    assert Counter(q["question_type"] for q in load_queries()) == TYPES


def test_null_gold_answer():
    nulls = [q for q in load_queries() if q["question_type"] == "null_query"]
    assert {q["answer"] for q in nulls} == {config.NULL_ANSWER}


def test_dates_are_utc_iso():
    assert all(a["published_at"].endswith("+00:00") for a in load_corpus())


def test_allocate_sums():
    assert allocate(TYPES, 300) == {"inference_query": 96, "comparison_query": 101,
                                    "temporal_query": 68, "null_query": 35}
    assert sum(allocate(TYPES, 60).values()) == 60


@pytest.fixture(scope="module")
def splits():
    return {n: json.loads(p.read_text(encoding="utf-8")) for n, p in (("dev", DEV_FILE), ("test", TEST_FILE))}


def test_split_sizes_and_no_overlap(splits):
    dev = {q["id"] for q in splits["dev"]["questions"]}
    test = {q["id"] for q in splits["test"]["questions"]}
    assert len(dev) == 60 and len(test) == 300
    assert not dev & test
    assert set(splits["test"]["subset_200"]) <= test and len(splits["test"]["subset_200"]) == 200


def test_split_per_type_counts_match(splits):
    byid = questions_by_id()
    for name in ("dev", "test"):
        got = Counter(byid[q["id"]]["question_type"] for q in splits[name]["questions"])
        assert dict(got) == splits[name]["per_type"]


def test_committed_splits_match_seeded_rebuild(splits):
    """Frozen: a fresh build with seed 42 must equal the committed files."""
    fresh = make_splits(config.EVAL_SEED)
    assert fresh["dev"] == splits["dev"]
    assert fresh["test"] == splits["test"]


def test_query_hashes_match_dataset_order(splits):
    byid = questions_by_id()
    for name in ("dev", "test"):
        for q in splits[name]["questions"]:
            assert query_hash(byid[q["id"]]["query"]) == q["query_sha"], q["id"]


def test_small_n_is_stratified_and_inside_split():
    dev_ids = {q["id"] for q in load_split("dev")}
    ten = load_split("dev", 10)
    assert len(ten) == 10 and {q["id"] for q in ten} <= dev_ids
    assert len({q["question_type"] for q in ten}) == 4
    assert [q["id"] for q in load_split("dev", 10)] == [q["id"] for q in ten]
