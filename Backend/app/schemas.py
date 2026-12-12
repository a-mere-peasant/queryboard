from __future__ import annotations
from langchain_core.messages import AIMessage

import uuid
from datetime import datetime
from enum import Enum
from typing import Generic, TypeVar, TypedDict

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


class DocumentStatus(str, Enum):
    uploaded = "uploaded"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class ChatRole(str, Enum):
    user = "user"
    assistant = "assistant"


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    storage_backend: str
    status: DocumentStatus
    error: str | None
    page_count: int | None
    chunk_count: int | None
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None
    summary: str | None = None


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255, examples=["Research"])

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class WorkspaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_at: datetime


class WorkspaceDocumentAdd(BaseModel):
    document_id: uuid.UUID


class ChatSessionCreate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class ChatSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str | None
    created_at: datetime


class Citation(BaseModel):
    number: int
    chunk_id: str
    document_id: uuid.UUID
    filename: str
    page: int | None
    snippet: str


class ChatMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    role: ChatRole
    content: str
    sources: list[Citation] | None
    created_at: datetime


class ChatMessageCreate(BaseModel):
    content: str = Field(min_length=1, examples=["What does the paper conclude?"])
    model: str = Field(default="gpt-5", examples=["gpt-5", "gpt-5-mini", "gpt-5.4-mini"])

    @field_validator("content", mode="before")
    @classmethod
    def strip_content(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class QueryRoute(str, Enum):
    unsafe = "unsafe"
    chitchat = "chitchat"
    query = "query"


class QueryRouteResponse(BaseModel):
    route: QueryRoute
    reply: str | None = None


class QueryRewriteResponse(BaseModel):
    query: str = Field(min_length=1)


class JudgeVerdict(str, Enum):
    correct = "correct"
    partial = "partial"
    incorrect = "incorrect"


class AnswerJudgement(BaseModel):
    verdict: JudgeVerdict
    score: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1)


class StructuredJudgeResponse(TypedDict):
    raw: AIMessage
    parsed: AnswerJudgement | None
    parsing_error: Exception | None


class StructuredLLMResponse(TypedDict):
    raw: AIMessage
    parsed: LLMResponse | None
    parsing_error: Exception | None


class StructuredRouteResponse(TypedDict):
    raw: AIMessage
    parsed: QueryRouteResponse | None
    parsing_error: Exception | None


class StructuredRewriteResponse(TypedDict):
    raw: AIMessage
    parsed: QueryRewriteResponse | None
    parsing_error: Exception | None


class LLMResponse(BaseModel):
    content: str = Field(min_length=1)
    follow_ups: list[str] | None = None


class ChatAnswer(BaseModel):
    user_message: ChatMessageRead
    assistant_message: ChatMessageRead
    citations: list[Citation]
    follow_ups: list[str] | None = None


class HealthResponse(BaseModel):
    status: str


class ReadyCheck(BaseModel):
    status: str
    latency_ms: float | None = None
    detail: str | None = None


class ReadyResponse(BaseModel):
    status: str
    checks: dict[str, ReadyCheck]


class DocumentStatusCounts(BaseModel):
    uploaded: int
    processing: int
    ready: int
    failed: int


class OpsDocumentStats(BaseModel):
    total: int
    by_status: DocumentStatusCounts
    total_pages: int
    total_chunks: int


class ProcessingMetrics(BaseModel):
    active_jobs: int
    all_time_processed: int
    all_time_failed: int
    failure_rate: float


class OpsStatsResponse(BaseModel):
    documents: OpsDocumentStats
    processing_metrics: ProcessingMetrics


class DocumentGroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    created_at: datetime


class DocumentGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class DocumentGroupAdd(BaseModel):
    document_id: uuid.UUID


class DocumentGroupWithDocuments(DocumentGroupRead):
    documents: list[dict] = []
