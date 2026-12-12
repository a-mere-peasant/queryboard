from __future__ import annotations
from app.schemas import (
    AnswerJudgement,
    LLMResponse,
    QueryRewriteResponse,
    QueryRouteResponse,
)
from langchain_core.runnables import Runnable

from functools import lru_cache

from langchain_openai import ChatOpenAI

from app.config import get_settings


def _build_chat_model(model: str) -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(
        model=model,
        api_key=settings.openai_key,
        timeout=settings.openai_timeout_seconds,
        max_retries=settings.openai_max_retries,
        temperature=0,
    )


@lru_cache(maxsize=1)
def get_chat_model(model_name: str = "gpt-5") -> Runnable:
    settings = get_settings()
    return _build_chat_model(model_name).with_structured_output(
        LLMResponse, method="json_schema", strict=True, include_raw=True
    )


@lru_cache(maxsize=1)
def get_router_model() -> Runnable:
    settings = get_settings()
    return _build_chat_model(settings.router_model).with_structured_output(
        QueryRouteResponse, method="json_schema", strict=True, include_raw=True
    )


@lru_cache(maxsize=1)
def get_rewrite_model() -> Runnable:
    settings = get_settings()
    return _build_chat_model(settings.rewrite_model).with_structured_output(
        QueryRewriteResponse, method="json_schema", strict=True, include_raw=True
    )


@lru_cache(maxsize=1)
def get_eval_judge_model() -> Runnable:
    settings = get_settings()
    return _build_chat_model(settings.eval_judge_model).with_structured_output(
        AnswerJudgement, method="json_schema", strict=True, include_raw=True
    )


@lru_cache(maxsize=1)
def get_summary_model() -> ChatOpenAI:
    settings = get_settings()
    return _build_chat_model(settings.llm_model)
