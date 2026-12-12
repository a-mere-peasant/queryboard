from __future__ import annotations

from app.retrieval import reciprocal_rank_fusion


def test_rrf_empty_inputs() -> None:
    assert reciprocal_rank_fusion([[], []], 60) == []


def test_rrf_equal_scores_tie_break_by_chunk_id() -> None:
    fused = reciprocal_rank_fusion([["b", "a"], ["a", "b"]], 60)
    assert [chunk_id for chunk_id, score in fused] == ["a", "b"]
    assert fused[0][1] == fused[1][1]


def test_rrf_orders_by_score() -> None:
    fused = reciprocal_rank_fusion([["a", "b"], ["a"]], 60)
    assert [chunk_id for chunk_id, score in fused] == ["a", "b"]
    assert fused[0][1] > fused[1][1]
