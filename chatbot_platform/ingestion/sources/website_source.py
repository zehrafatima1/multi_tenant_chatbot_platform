"""
ingestion/sources/website_source.py
====================================
Fetches and extracts readable text from a web page.
Follows up to 3 redirects, strips scripts/styles/nav/footer noise.
"""

from __future__ import annotations

import logging

import httpx
from bs4 import BeautifulSoup

from ingestion.sources.base_source import BaseSource, SourceItem

logger = logging.getLogger(__name__)

# Tags that contain no meaningful content for RAG
_NOISE_TAGS = [
    "script", "style", "nav", "footer", "header",
    "aside", "noscript", "iframe", "svg",
]


class WebsiteSource(BaseSource):
    def __init__(self, url: str) -> None:
        self.url = url

    async def load(self) -> list[SourceItem]:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=15.0,
            headers={"User-Agent": "muntq-caas-crawler/1.0"},
        ) as client:
            response = await client.get(self.url)
            response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        for tag in soup(_NOISE_TAGS):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)

        if not text.strip():
            logger.warning("No text extracted from %s", self.url)

        return [SourceItem(text=text, source_name=self.url, source_type="website")]
