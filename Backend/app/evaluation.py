from __future__ import annotations

import json
import math
import time
import uuid
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import ChatSession, Document, Workspace, WorkspaceDocument
from app.schemas import AnswerJudgement, JudgeVerdict, QueryRoute
from app.services.rag import AnswerTrace, answer_question, create_chat_session

_JUDGE_PROMPT = """
You are evaluating a document question-answering assistant.
Compare the candidate answer with the reference answer for factual correctness.
Use these verdicts:
- "correct": the candidate contains the key facts of the reference and does not
  contradict it.
- "partial": the candidate contains some key facts but misses important facts or
  adds unsupported claims.
- "incorrect": the candidate contradicts the reference, misses the core answer,
  or answers a different question.

Allow paraphrasing and differences in style. Score factual correctness from 0.0
to 1.0 and give a short reason.
"""


class GoldenQuestion(BaseModel):
    id: str | None = None
    question: str = Field(min_length=1)
    answer: str = Field(min_length=1)
    expected_route: QueryRoute = QueryRoute.query


@dataclass
class EvaluationModels:
    embeddings: Embeddings
    chat_model: Any
    router_model: Any
    rewrite_model: Any
    judge_model: Any | None = None


def load_dataset(path: Path) -> list[GoldenQuestion]:
    items: list[GoldenQuestion] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                items.append(GoldenQuestion.model_validate_json(line))
            except ValidationError as exc:
                raise ValueError(
                    f"Invalid golden dataset line {line_number}: {exc}"
                ) from exc
    if not items:
        raise ValueError("The golden dataset is empty")
    return items


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)


def percentile(values: Sequence[float], percent: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (percent / 100.0)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    weight = rank - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _stats(values: list[float]) -> dict[str, float | int | None]:
    if not values:
        return {
            "count": 0,
            "mean": None,
            "median": None,
            "p50": None,
            "p95": None,
            "max": None,
        }
    return {
        "count": len(values),
        "mean": round(sum(values) / len(values), 4),
        "median": round(percentile(values, 50) or 0.0, 4),
        "p50": round(percentile(values, 50) or 0.0, 4),
        "p95": round(percentile(values, 95) or 0.0, 4),
        "max": round(max(values), 4),
    }


def _workspace_ready_document_count(
    session: Session, workspace_id: uuid.UUID
) -> int:
    return (
        session.scalar(
            select(func.count())
            .select_from(WorkspaceDocument)
            .join(Document, Document.id == WorkspaceDocument.document_id)
            .where(
                WorkspaceDocument.workspace_id == workspace_id,
                Document.status == "ready",
            )
        )
        or 0
    )


def judge_answer(
    judge_model: Any,
    question: str,
    expected_answer: str,
    actual_answer: str,
) -> AnswerJudgement:
    messages = [
        SystemMessage(content=_JUDGE_PROMPT),
        HumanMessage(
            content=(
                f"Question:\n{question}\n\n"
                f"Reference answer:\n{expected_answer}\n\n"
                f"Candidate answer:\n{actual_answer}"
            )
        ),
    ]
    response = judge_model.invoke(messages)
    if response["parsing_error"] is not None:
        raise response["parsing_error"]
    if response["parsed"] is None:
        raise ValueError("parsed value is None")
    return response["parsed"]


def _judge_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    judged = [result for result in results if result["judge_verdict"] is not None]
    if not judged:
        return {
            "count": 0,
            "correct_rate": None,
            "lenient_rate": None,
            "mean_score": None,
            "verdicts": {},
        }
    verdicts = Counter(result["judge_verdict"] for result in judged)
    return {
        "count": len(judged),
        "correct_rate": round(
            verdicts.get(JudgeVerdict.correct.value, 0) / len(judged), 4
        ),
        "lenient_rate": round(
            (
                verdicts.get(JudgeVerdict.correct.value, 0)
                + verdicts.get(JudgeVerdict.partial.value, 0)
            )
            / len(judged),
            4,
        ),
        "mean_score": round(
            sum(result["judge_score"] for result in judged) / len(judged), 4
        ),
        "verdicts": dict(verdicts),
    }


def _summarize(
    workspace_id: uuid.UUID,
    results: list[dict[str, Any]],
    correctness: str,
    cosine_threshold: float,
) -> dict[str, Any]:
    evaluated = [result for result in results if result["error"] is None]
    route_counts = Counter(
        result["actual_route"] or "error" for result in results
    )
    route_correct = [
        1.0 if result["route_correct"] else 0.0 for result in evaluated
    ]

    cosine_values = [
        result["cosine_similarity"]
        for result in evaluated
        if result["cosine_similarity"] is not None
    ]
    latency_values = [result["latency_ms"] for result in evaluated]

    stages = ["router", "rewrite", "retrieval", "answer"]
    stage_latency = {
        stage: _stats(
            [
                result["stage_latency_ms"][stage]
                for result in evaluated
                if stage in result["stage_latency_ms"]
            ]
        )
        for stage in stages
    }

    return {
        "workspace_id": str(workspace_id),
        "dataset_size": len(results),
        "evaluated": len(evaluated),
        "errors": len(results) - len(evaluated),
        "correctness_mode": correctness,
        "route": {
            "accuracy": round(
                sum(route_correct) / len(route_correct), 4
            )
            if route_correct
            else None,
            "counts": dict(route_counts),
        },
        "cosine": {
            "threshold": cosine_threshold,
            "pass_rate": round(
                sum(1 for value in cosine_values if value >= cosine_threshold)
                / len(cosine_values),
                4,
            )
            if cosine_values
            else None,
            **_stats(cosine_values),
        },
        "judge": _judge_metrics(results),
        "latency_ms": {
            "total": _stats(latency_values),
            "stages": stage_latency,
        },
    }


def run_evaluation(
    session_factory: Callable[[], Session],
    settings: Settings,
    workspace_id: uuid.UUID,
    dataset: Sequence[GoldenQuestion],
    models: EvaluationModels,
    output_dir: Path,
    correctness: str = "cosine",
    cosine_threshold: float = 0.85,
) -> dict[str, Any]:
    if correctness not in {"cosine", "llm", "both"}:
        raise ValueError("correctness must be cosine, llm, or both")
    if correctness in {"llm", "both"} and models.judge_model is None:
        raise ValueError("An LLM judge model is required for llm correctness")

    with session_factory() as session:
        if session.get(Workspace, workspace_id) is None:
            raise ValueError(f"Workspace {workspace_id} does not exist")
        if _workspace_ready_document_count(session, workspace_id) == 0:
            raise ValueError(f"Workspace {workspace_id} has no ready documents")

    results: list[dict[str, Any]] = []
    created_sessions: list[uuid.UUID] = []
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    try:
        for index, item in enumerate(dataset, start=1):
            item_id = item.id or f"q{index}"
            actual_answer: str | None = None
            citation_count: int | None = None
            started_at = time.perf_counter()
            trace = AnswerTrace()
            error: str | None = None

            with session_factory() as session:
                try:
                    chat_session = create_chat_session(
                        session,
                        workspace_id,
                        title=f"eval:{run_id}:{item_id}"[:255],
                    )
                    created_sessions.append(chat_session.id)
                    answer = answer_question(
                        session,
                        settings,
                        models.embeddings,
                        models.chat_model,
                        models.router_model,
                        models.rewrite_model,
                        chat_session.id,
                        item.question,
                        trace=trace,
                    )
                    actual_answer = answer.assistant_message.content
                    citation_count = len(answer.citations)
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"

            latency_ms = round((time.perf_counter() - started_at) * 1000, 2)
            cosine: float | None = None
            judge: AnswerJudgement | None = None
            judge_error: str | None = None

            if actual_answer is not None and correctness in {"cosine", "both"}:
                try:
                    vectors = models.embeddings.embed_documents(
                        [item.answer, actual_answer]
                    )
                    cosine = round(cosine_similarity(vectors[0], vectors[1]), 4)
                except Exception as exc:
                    error = f"cosine_error: {type(exc).__name__}: {exc}"

            if (
                actual_answer is not None
                and correctness in {"llm", "both"}
                and models.judge_model is not None
            ):
                try:
                    judge = judge_answer(
                        models.judge_model,
                        item.question,
                        item.answer,
                        actual_answer,
                    )
                except Exception as exc:
                    judge_error = f"{type(exc).__name__}: {exc}"

            results.append(
                {
                    "id": item_id,
                    "question": item.question,
                    "expected_answer": item.answer,
                    "actual_answer": actual_answer,
                    "expected_route": item.expected_route.value,
                    "actual_route": trace.route,
                    "route_correct": trace.route == item.expected_route.value,
                    "cosine_similarity": cosine,
                    "judge_verdict": judge.verdict.value if judge else None,
                    "judge_score": round(judge.score, 4) if judge else None,
                    "judge_reason": judge.reason if judge else None,
                    "judge_error": judge_error,
                    "latency_ms": latency_ms,
                    "stage_latency_ms": trace.timings_ms,
                    "citations": citation_count,
                    "error": error,
                }
            )
    finally:
        if created_sessions:
            with session_factory() as session:
                session.execute(
                    delete(ChatSession).where(ChatSession.id.in_(created_sessions))
                )
                session.commit()

    summary = _summarize(workspace_id, results, correctness, cosine_threshold)
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "results.jsonl").open("w", encoding="utf-8") as handle:
        for result in results:
            handle.write(json.dumps(result) + "\n")
    with (output_dir / "summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    return summary
