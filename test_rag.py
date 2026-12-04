"""Unit tests for the parts the evaluation's credibility depends on: RRF math and the metrics."""
import pytest

from eval import precision_at_k, recall_at_k, reciprocal_rank
from rag import rrf


def test_rrf_toy_example():
    vector = ["a", "b", "c"]
    bm25 = ["c", "a", "d"]
    fused = dict(rrf([vector, bm25], k=60))
    # a: 1/61 + 1/62, c: 1/63 + 1/61, b: 1/62, d: 1/63
    assert fused["a"] == pytest.approx(1 / 61 + 1 / 62)
    assert fused["c"] == pytest.approx(1 / 63 + 1 / 61)
    assert fused["b"] == pytest.approx(1 / 62)
    assert [doc for doc, _ in rrf([vector, bm25], k=60)] == ["a", "c", "b", "d"]


def test_rrf_k_changes_weight_of_top_rank():
    # "x" is #1 in one list only; "y" is #2 and #3. Small k favours the single #1, large k favours consensus.
    lists = [["x", "y"], ["z", "w", "y"]]
    assert rrf(lists, k=0)[0][0] == "x"   # x = z = 1/1 > y = 1/2 + 1/3; x/z tie broken by id
    assert rrf(lists, k=60)[0][0] == "y"  # y = 1/62 + 1/63 > x = 1/61


def test_metrics_toy_example():
    ranked = ["s1", "s2", "s3", "s4", "s5"]
    relevant = {"s2", "s5", "s9"}
    assert recall_at_k(ranked, relevant, 1) == 0
    assert recall_at_k(ranked, relevant, 3) == pytest.approx(1 / 3)
    assert recall_at_k(ranked, relevant, 5) == pytest.approx(2 / 3)
    assert precision_at_k(ranked, relevant, 1) == 0
    assert precision_at_k(ranked, relevant, 5) == pytest.approx(2 / 5)
    assert reciprocal_rank(ranked, relevant) == pytest.approx(1 / 2)
    assert reciprocal_rank(ranked, {"nope"}) == 0
