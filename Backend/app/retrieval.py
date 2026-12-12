from __future__ import annotations
import logging

import uuid
from dataclasses import dataclass
from typing import Any

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict
from sqlalchemy import text

from app.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievedChunk:
    id: str
    document_id: uuid.UUID
    chunk_index: int
    page: int | None
    content: str
    filename: str
    score: float


_WORKSPACE_FILTER = """
c.document_id IN (
    SELECT wd.document_id
    FROM workspace_documents wd
    JOIN documents ready_doc ON ready_doc.id = wd.document_id
    WHERE wd.workspace_id = :workspace_id
      AND ready_doc.status = 'ready'
    UNION
    SELECT gd.document_id
    FROM group_documents gd
    JOIN workspace_groups wg ON gd.group_id = wg.group_id
    JOIN documents ready_doc ON ready_doc.id = gd.document_id
    WHERE wg.workspace_id = :workspace_id
      AND ready_doc.status = 'ready'
)
"""

_VECTOR_SQL = f"""
SELECT
    c.id,
    c.document_id,
    c.chunk_index,
    c.page,
    c.content,
    d.filename,
    (c.embedding <=> CAST(:query_embedding AS vector)) AS score
FROM chunks c
JOIN documents d ON d.id = c.document_id
WHERE {_WORKSPACE_FILTER}
ORDER BY score ASC, c.id ASC
LIMIT :candidate_limit
"""

_KEYWORD_SQL = f"""
WITH query AS (
    SELECT websearch_to_tsquery(CAST(:fts_config AS regconfig), :query) AS tsq
)
SELECT
    c.id,
    c.document_id,
    c.chunk_index,
    c.page,
    c.content,
    d.filename,
    ts_rank_cd(c.tsv, query.tsq) AS score
FROM chunks c
JOIN documents d ON d.id = c.document_id
CROSS JOIN query
WHERE c.tsv @@ query.tsq
  AND {_WORKSPACE_FILTER}
ORDER BY score DESC, c.id ASC
LIMIT :candidate_limit
"""


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]], rrf_k: int
) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + (1.0 / (rrf_k + rank))
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


class HybridRetriever(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    session: Any
    settings: Any
    embeddings: Any
    workspace_id: uuid.UUID

    def _get_relevant_documents(
        self, query: str, *, run_manager: Any = None
    ) -> list[Document]:
        return [
            Document(
                page_content=chunk.content,
                metadata={
                    "chunk_id": chunk.id,
                    "document_id": str(chunk.document_id),
                    "filename": chunk.filename,
                    "page": chunk.page,
                    "score": chunk.score,
                },
            )
            for chunk in self.retrieve(query)
        ]

    def retrieve(self, query: str) -> list[RetrievedChunk]:
        settings: Settings = self.settings
        query_vector = self.embeddings.embed_query(query)
        query_embedding = "[" + ",".join(str(value) for value in query_vector) + "]"

        self.session.execute(
            text(f"SET LOCAL hnsw.ef_search = {int(settings.hnsw_ef_search)}")
        )
        vector_rows = (
            self.session.execute(
                text(_VECTOR_SQL),
                {
                    "workspace_id": self.workspace_id,
                    "query_embedding": query_embedding,
                    "candidate_limit": settings.hybrid_candidates,
                },
            )
            .mappings()
            .all()
        )

        keyword_rows = (
            self.session.execute(
                text(_KEYWORD_SQL),
                {
                    "workspace_id": self.workspace_id,
                    "fts_config": settings.fts_config,
                    "query": query,
                    "candidate_limit": settings.hybrid_candidates,
                },
            )
            .mappings()
            .all()
        )
        if not vector_rows and not keyword_rows:
            return []
        vector_rows_selected = [
            row for row in vector_rows if row.score <= settings.dist_threshold
        ]
        keyword_rows_trimmed = keyword_rows[: len(vector_rows_selected)]

        if not vector_rows_selected and not keyword_rows_trimmed:
            return []

        logger.info(
            "retrieved %s rows using vector search after thresholding",
            len(vector_rows_selected),
        )
        rows_by_id: dict[str, Any] = {}
        for rows in (vector_rows_selected, keyword_rows_trimmed):
            for row in rows:
                rows_by_id.setdefault(row["id"], row)

        ordered = reciprocal_rank_fusion(
            [
                [row["id"] for row in vector_rows_selected],
                [row["id"] for row in keyword_rows_trimmed],
            ],
            settings.rrf_k,
        )
        results: list[RetrievedChunk] = []
        for chunk_id, score in ordered[: settings.retrieval_k]:
            row = rows_by_id[chunk_id]
            results.append(
                RetrievedChunk(
                    id=row["id"],
                    document_id=row["document_id"],
                    chunk_index=row["chunk_index"],
                    page=row["page"],
                    content=row["content"],
                    filename=row["filename"],
                    score=score,
                )
            )

        return results
