from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_text_splitters import NLTKTextSplitter

from app.config import Settings
from app.exceptions import EmbeddingDimensionError
from app.parsers.base import ParsedDocument

logger = logging.getLogger(__name__)

try:
    import nltk

    try:
        nltk.data.find("tokenizers/punkt")
    except LookupError:
        nltk.download("punkt", quiet=True)
except ImportError:  # pragma: no cover - nltk is a required dependency
    raise

_SUMMARY_PROMPT = """
Summarize the following document content in two or three sentences.
Focus on the main topic and key findings.
Do not mention that you are summarizing extracted text.
"""


def generate_summary(
    chat_model: BaseChatModel,
    chunks: list[TextChunk],
) -> str:
    context = "\n\n".join(chunk.content for chunk in chunks)
    messages = [
        SystemMessage(content=_SUMMARY_PROMPT),
        HumanMessage(content=context),
    ]
    response = chat_model.invoke(messages)
    content = getattr(response, "content", response)
    if isinstance(content, str):
        return content
    return str(content)


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    page: int | None
    content: str


def chunk_document(parsed: ParsedDocument, settings: Settings) -> list[TextChunk]:
    started = time.monotonic()
    splitter = NLTKTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    chunks: list[TextChunk] = []
    for page in parsed.pages:
        page_chunks = 0
        for text in splitter.split_text(page.text):
            if not text.strip():
                continue
            chunks.append(
                TextChunk(
                    chunk_index=len(chunks),
                    page=page.page,
                    content=text,
                )
            )
            page_chunks += 1
        logger.debug(
            "Split parsed page",
            extra={
                "details": {
                    "page": page.page,
                    "chars": len(page.text),
                    "chunks": page_chunks,
                }
            },
        )

    logger.info(
        "Document chunking completed",
        extra={
            "details": {
                "pages": len(parsed.pages),
                "page_count": parsed.page_count,
                "chunks": len(chunks),
                "elapsed_ms": round((time.monotonic() - started) * 1000, 1),
            }
        },
    )
    return chunks


def embed_chunks(
    chunks: list[TextChunk],
    embeddings: Embeddings,
    settings: Settings,
) -> list[list[float]]:
    started = time.monotonic()
    vectors: list[list[float]] = []
    batch_size = settings.embedding_batch_size
    total_batches = (len(chunks) + batch_size - 1) // batch_size
    logger.info(
        "Embedding started",
        extra={
            "details": {
                "chunks": len(chunks),
                "batch_size": batch_size,
                "batches": total_batches,
            }
        },
    )

    for batch_number, start in enumerate(range(0, len(chunks), batch_size), start=1):
        batch = chunks[start : start + batch_size]
        logger.debug(
            "Embedding batch started",
            extra={
                "details": {
                    "batch": batch_number,
                    "batches": total_batches,
                    "chunks": len(batch),
                }
            },
        )
        batch_vectors = embeddings.embed_documents([chunk.content for chunk in batch])
        if len(batch_vectors) != len(batch):
            raise RuntimeError(
                "Embedding provider returned the wrong number of vectors"
            )
        for vector in batch_vectors:
            if len(vector) != settings.embedding_dim:
                raise EmbeddingDimensionError(
                    "Embedding provider returned a vector with an unexpected dimension"
                )
            vectors.append(list(vector))

    logger.info(
        "Embedding completed",
        extra={
            "details": {
                "chunks": len(chunks),
                "vectors": len(vectors),
                "elapsed_ms": round((time.monotonic() - started) * 1000, 1),
            }
        },
    )
    return vectors
