from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from app.exceptions import UnsupportedDocumentError
from app.parsers.base import ParsedDocument
from app.parsers.docx import parse_docx
from app.parsers.pdf import parse_pdf
from app.parsers.pptx import parse_pptx

logger = logging.getLogger(__name__)

DOCX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
PPTX_CONTENT_TYPE = (
    "application/vnd.openxmlformats-officedocument.presentationml.presentation"
)

PARSERS: dict[str, Callable[[Path], ParsedDocument]] = {
    "application/pdf": parse_pdf,
    DOCX_CONTENT_TYPE: parse_docx,
    PPTX_CONTENT_TYPE: parse_pptx,
}


def parse_document(path: Path, content_type: str) -> ParsedDocument:
    normalized = content_type.split(";", 1)[0].strip().lower()
    parser = PARSERS.get(normalized)
    if parser is None:
        logger.warning(
            "No parser is registered for the document content type",
            extra={"details": {"content_type": normalized or None}},
        )
        raise UnsupportedDocumentError(
            f"Unsupported document content type: {normalized or 'unknown'}"
        )
    logger.info(
        "Dispatching document to parser",
        extra={
            "details": {
                "content_type": normalized,
                "parser": parser.__name__,
                "filename": path.name,
            }
        },
    )
    return parser(path)
