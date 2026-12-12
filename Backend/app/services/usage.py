from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import LLMUsage

MODEL_PRICING = {
    "gpt-5-nano": {"input_per_1m": 0.05, "output_per_1m": 0.40},
    "gpt-5-mini": {"input_per_1m": 0.25, "output_per_1m": 2.00},
    "gpt-5": {"input_per_1m": 1.25, "output_per_1m": 10.00},
    "gpt-5.4-mini": {"input_per_1m": 0.75, "output_per_1m": 4.50},
    "gpt-4o": {"input_per_1m": 2.50, "output_per_1m": 10.00},
    "gpt-4o-mini": {"input_per_1m": 0.150, "output_per_1m": 0.600},
    "gpt-3.5-turbo": {"input_per_1m": 0.500, "output_per_1m": 1.500},
}


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> Decimal:
    pricing = MODEL_PRICING.get(model)
    if pricing is None:
        return Decimal("0")
    input_cost = Decimal(prompt_tokens) / Decimal(1_000_000) * Decimal(
        str(pricing["input_per_1m"])
    )
    output_cost = Decimal(completion_tokens) / Decimal(1_000_000) * Decimal(
        str(pricing["output_per_1m"])
    )
    return input_cost + output_cost


def record_usage(
    session: Session,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    chat_session_id: UUID | None = None,
    workspace_id: UUID | None = None,
) -> Decimal:
    cost = calculate_cost(model, prompt_tokens, completion_tokens)
    usage = LLMUsage(
        session_id=chat_session_id,
        workspace_id=workspace_id,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost,
    )
    session.add(usage)
    session.commit()
    return cost


def get_session_cost(session: Session, session_id: UUID) -> Decimal:
    total = session.scalar(
        select(func.coalesce(func.sum(LLMUsage.cost_usd), 0)).where(
            LLMUsage.session_id == session_id
        )
    )
    return Decimal(str(total or 0))


def get_workspace_cost(session: Session, workspace_id: UUID) -> Decimal:
    total = session.scalar(
        select(func.coalesce(func.sum(LLMUsage.cost_usd), 0)).where(
            LLMUsage.workspace_id == workspace_id
        )
    )
    return Decimal(str(total or 0))


def get_global_cost(session: Session) -> Decimal:
    total = session.scalar(
        select(func.coalesce(func.sum(LLMUsage.cost_usd), 0))
    )
    return Decimal(str(total or 0))
