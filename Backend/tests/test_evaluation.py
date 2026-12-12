from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import func, select

from app.config import get_settings
from app.db import SessionLocal
from app.evaluation import (
    EvaluationModels,
    GoldenQuestion,
    cosine_similarity,
    load_dataset,
    percentile,
    run_evaluation,
)
from app.models import ChatSession
from app.schemas import AnswerJudgement, JudgeVerdict, QueryRoute
from tests.conftest import (
    FakeChatModel,
    FakeEmbeddings,
    FakeRewriteModel,
    FakeRouterModel,
)


def test_cosine_similarity_edges() -> None:
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0
    assert cosine_similarity([0.0, 0.0], [1.0, 0.0]) == 0.0
    assert cosine_similarity([1.0], [1.0, 0.0]) == 0.0


def test_percentile_interpolates() -> None:
    assert percentile([10.0, 20.0, 30.0], 50) == 20.0
    assert percentile([10.0, 20.0], 95) == pytest.approx(19.5)
    assert percentile([], 95) is None


def test_load_dataset_rejects_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "empty.jsonl"
    path.write_text("\n", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_dataset(path)


def test_run_evaluation_end_to_end(
    client: TestClient,
    ingest: callable,
    fake_embeddings: FakeEmbeddings,
    fake_chat_model: FakeChatModel,
    fake_router_model: FakeRouterModel,
    fake_rewrite_model: FakeRewriteModel,
    tmp_path: Path,
) -> None:
    class FakeJudge:
        def invoke(self, messages: object) -> object:
            return {
                "raw": AIMessage(content="correct"),
                "parsed": AnswerJudgement(
                    verdict=JudgeVerdict.correct,
                    score=1.0,
                    reason="Matches the reference answer.",
                ),
                "parsing_error": None,
            }

    document_id = ingest("Paris is the capital of France.")
    workspace_id = client.post(
        "/v1/workspaces", json={"name": "Evaluation"}
    ).json()["id"]
    client.post(
        f"/v1/workspaces/{workspace_id}/documents",
        json={"document_id": document_id},
    )

    dataset = [
        GoldenQuestion(
            id="q1",
            question="What is the capital of France?",
            answer="The answer is supported by [1].",
            expected_route=QueryRoute.query,
        )
    ]
    models = EvaluationModels(
        embeddings=fake_embeddings,
        chat_model=fake_chat_model,
        router_model=fake_router_model,
        rewrite_model=fake_rewrite_model,
        judge_model=FakeJudge(),
    )

    summary = run_evaluation(
        SessionLocal,
        get_settings(),
        uuid.UUID(workspace_id),
        dataset,
        models,
        tmp_path,
        correctness="both",
    )

    assert summary["dataset_size"] == 1
    assert summary["evaluated"] == 1
    assert summary["errors"] == 0
    assert summary["route"]["accuracy"] == 1.0
    assert summary["route"]["counts"] == {"query": 1}
    assert summary["cosine"]["mean"] == pytest.approx(1.0)
    assert summary["judge"]["correct_rate"] == 1.0
    assert summary["latency_ms"]["total"]["count"] == 1
    assert summary["latency_ms"]["stages"]["router"]["count"] == 1
    assert summary["latency_ms"]["stages"]["answer"]["count"] == 1
    assert (tmp_path / "results.jsonl").exists()
    assert (tmp_path / "summary.json").exists()

    with SessionLocal() as session:
        count = session.scalar(
            select(func.count())
            .select_from(ChatSession)
            .where(ChatSession.workspace_id == uuid.UUID(workspace_id))
        )
    assert count == 0
