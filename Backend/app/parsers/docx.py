from __future__ import annotations

from pathlib import Path

from docx import Document as load_docx
from docx.document import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table, _Cell
from docx.text.paragraph import Paragraph

from app.exceptions import InvalidDocumentError, NoExtractableTextError
from app.parsers.base import ParsedDocument, ParsedPage


def _iter_block_items(parent: DocxDocument | _Cell):
    if isinstance(parent, DocxDocument):
        parent_element = parent.element.body
    else:
        parent_element = parent._tc

    for child in parent_element.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)


def _append_block_text(block: Paragraph | Table, lines: list[str]) -> None:
    if isinstance(block, Paragraph):
        text = block.text.strip()
        if text:
            lines.append(text)
        return

    for row in block.rows:
        cells: list[str] = []
        for cell in row.cells:
            cell_lines: list[str] = []
            for cell_block in _iter_block_items(cell):
                _append_block_text(cell_block, cell_lines)
            cell_text = " ".join(cell_lines).strip()
            if cell_text:
                cells.append(cell_text)
        if cells:
            lines.append(" | ".join(cells))


def parse_docx(path: Path) -> ParsedDocument:
    try:
        document = load_docx(str(path))
        lines: list[str] = []
        for block in _iter_block_items(document):
            _append_block_text(block, lines)
    except Exception as exc:
        raise InvalidDocumentError("The uploaded file is not a readable DOCX") from exc

    text = "\n\n".join(lines).strip()
    if not text:
        raise NoExtractableTextError("The DOCX contains no extractable text")

    return ParsedDocument(
        pages=[ParsedPage(page=1, text=text)],
        page_count=1,
    )
