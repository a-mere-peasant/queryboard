from __future__ import annotations

from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from pypdf import PdfReader

from app.exceptions import EncryptedPdfError, InvalidPdfError, NoExtractableTextError
from app.parsers.base import ParsedDocument, ParsedPage


def parse_pdf(path: Path) -> ParsedDocument:
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise EncryptedPdfError("The PDF is password-protected or encrypted")
        documents = PyPDFLoader(str(path)).load()
    except EncryptedPdfError:
        raise
    except Exception as exc:
        message = str(exc).lower()
        if "encrypt" in message or "password" in message or "decrypt" in message:
            raise EncryptedPdfError(
                "The PDF is password-protected or encrypted"
            ) from exc
        raise InvalidPdfError("The uploaded file is not a readable PDF") from exc

    pages: list[ParsedPage] = []
    for index, document in enumerate(documents):
        raw_page = document.metadata.get("page", index)
        try:
            page = int(raw_page) + 1
        except (TypeError, ValueError):
            page = index + 1
        pages.append(ParsedPage(page=page, text=document.page_content or ""))

    if not any(page.text.strip() for page in pages):
        raise NoExtractableTextError("The PDF contains no extractable text")

    return ParsedDocument(pages=pages, page_count=len(documents))
