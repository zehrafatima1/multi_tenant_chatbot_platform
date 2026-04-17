"""
ingestion/sources/pdf_source.py
================================
Extracts text from a PDF file provided as raw bytes.
Used for both regular PDFs and policy documents.
"""

from __future__ import annotations

import io
import logging

from pypdf import PdfReader

from ingestion.sources.base_source import BaseSource, SourceItem

logger = logging.getLogger(__name__)


class PDFSource(BaseSource):
    def __init__(
        self,
        file_bytes: bytes,
        filename: str,
        source_type: str = "pdf",  # 'pdf' | 'policy'
    ) -> None:
        self.file_bytes = file_bytes
        self.filename = filename
        self.source_type = source_type

    async def load(self) -> list[SourceItem]:
        reader = PdfReader(io.BytesIO(self.file_bytes))
        pages: list[str] = []

        for page_num, page in enumerate(reader.pages, start=1):
            text = page.extract_text()
            if text:
                pages.append(text)
            else:
                logger.debug("Page %d of %s had no extractable text.", page_num, self.filename)

        if not pages:
            logger.warning("No text extracted from PDF: %s", self.filename)
            return []

        full_text = "\n".join(pages)
        return [
            SourceItem(
                text=full_text,
                source_name=self.filename,
                source_type=self.source_type,
            )
        ]
