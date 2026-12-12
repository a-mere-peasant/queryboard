from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.exceptions import InvalidDocumentError, NoExtractableTextError
from app.parsers.base import ParsedDocument, ParsedPage


def _shape_sort_key(shape: object) -> tuple[int, int]:
    top = getattr(shape, "top", None)
    left = getattr(shape, "left", None)
    return (
        int(top) if top is not None else 0,
        int(left) if left is not None else 0,
    )


def _append_shape_text(shape: object, lines: list[str]) -> None:
    if getattr(shape, "shape_type", None) == MSO_SHAPE_TYPE.GROUP:
        for child in getattr(shape, "shapes", []):
            _append_shape_text(child, lines)
        return

    if getattr(shape, "has_text_frame", False):
        for paragraph in shape.text_frame.paragraphs:
            text = paragraph.text.strip()
            if text:
                lines.append(text)

    if getattr(shape, "has_table", False):
        for row in shape.table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                lines.append(" | ".join(cells))


def _slide_lines(slide: object) -> list[str]:
    lines: list[str] = []
    for shape in sorted(slide.shapes, key=_shape_sort_key):
        _append_shape_text(shape, lines)

    if getattr(slide, "has_notes_slide", False):
        notes = slide.notes_slide.notes_text_frame.text.strip()
        if notes:
            lines.append(notes)

    return lines


def parse_pptx(path: Path) -> ParsedDocument:
    try:
        presentation = Presentation(str(path))
        pages: list[ParsedPage] = []
        for index, slide in enumerate(presentation.slides, start=1):
            lines = _slide_lines(slide)
            text = "\n".join(lines).strip()
            if text:
                pages.append(ParsedPage(page=index, text=text))
    except Exception as exc:
        raise InvalidDocumentError("The uploaded file is not a readable PPTX") from exc

    if not pages:
        raise NoExtractableTextError("The PPTX contains no extractable text")

    return ParsedDocument(pages=pages, page_count=len(presentation.slides))
