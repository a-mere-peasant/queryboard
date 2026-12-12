from __future__ import annotations

import argparse
import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

from app.config import get_settings
from app.db import SessionLocal
from app.embeddings import get_embeddings
from app.evaluation import (
    EvaluationModels,
    load_dataset,
    run_evaluation,
)
from app.llm import (
    get_chat_model,
    get_eval_judge_model,
    get_rewrite_model,
    get_router_model,
)

BASE_DIR = Path(__file__).resolve().parents[1]


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a small end-to-end chat evaluation against a workspace."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        required=True,
        help="JSONL file with question, answer, and optional id/expected_route.",
    )
    parser.add_argument(
        "--workspace-id",
        type=uuid.UUID,
        required=True,
        help="Existing workspace containing the ready documents to evaluate.",
    )
    parser.add_argument(
        "--correctness",
        choices=["cosine", "llm", "both"],
        default="cosine",
        help="How to score answer correctness.",
    )
    parser.add_argument(
        "--cosine-threshold",
        type=float,
        default=0.85,
        help="Cosine similarity threshold used for the pass rate.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only evaluate the first N dataset items.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output directory. Defaults to eval/results/<timestamp>.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    dataset = load_dataset(args.dataset)
    if args.limit is not None:
        dataset = dataset[: args.limit]

    correctness = args.correctness
    judge_model = (
        get_eval_judge_model() if correctness in {"llm", "both"} else None
    )
    models = EvaluationModels(
        embeddings=get_embeddings(),
        chat_model=get_chat_model(),
        router_model=get_router_model(),
        rewrite_model=get_rewrite_model(),
        judge_model=judge_model,
    )
    output_dir = args.output or (
        BASE_DIR
        / "eval"
        / "results"
        / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    )
    summary = run_evaluation(
        SessionLocal,
        get_settings(),
        args.workspace_id,
        dataset,
        models,
        output_dir,
        correctness=correctness,
        cosine_threshold=args.cosine_threshold,
    )
    print(json.dumps(summary, indent=2))
    print(f"\nResults written to {output_dir}")


if __name__ == "__main__":
    main()
