"""
ingestion/chunker.py
====================
Splits cleaned text into overlapping chunks.
Uses tiktoken for accurate token counting when available,
falls back to a character approximation otherwise.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

try:
    import tiktoken
    _TOKENIZER = tiktoken.get_encoding("cl100k_base")
    _USE_TIKTOKEN = True
except ImportError:
    _TOKENIZER = None
    _USE_TIKTOKEN = False
    logger.info("tiktoken not installed — using character-based chunking approximation.")


class Chunker:
    """
    Splits text into overlapping token windows.

    Args:
        chunk_size: Target number of tokens per chunk.
        overlap:    Number of tokens shared between consecutive chunks.
    """

    # Approximate chars per token for the fallback path
    _CHARS_PER_TOKEN = 4

    def __init__(self, chunk_size: int = 600, overlap: int = 100) -> None:
        if overlap >= chunk_size:
            raise ValueError("overlap must be less than chunk_size")
        self.chunk_size = chunk_size
        self.overlap = overlap

    def split(self, text: str) -> list[str]:
        if not text.strip():
            return []
        if _USE_TIKTOKEN:
            return self._split_with_tiktoken(text)
        return self._split_character_based(text)

    # ------------------------------------------------------------------
    # Tiktoken path (accurate)
    # ------------------------------------------------------------------

    def _split_with_tiktoken(self, text: str) -> list[str]:
        tokens = _TOKENIZER.encode(text)
        chunks: list[str] = []
        step = self.chunk_size - self.overlap
        for start in range(0, len(tokens), step):
            window = tokens[start : start + self.chunk_size]
            chunks.append(_TOKENIZER.decode(window))
            if start + self.chunk_size >= len(tokens):
                break
        return [c for c in chunks if c.strip()]

    # ------------------------------------------------------------------
    # Character-based fallback
    # ------------------------------------------------------------------

    def _split_character_based(self, text: str) -> list[str]:
        size = self.chunk_size * self._CHARS_PER_TOKEN
        step = (self.chunk_size - self.overlap) * self._CHARS_PER_TOKEN
        chunks: list[str] = []
        start = 0
        while start < len(text):
            chunks.append(text[start : start + size])
            start += step
        return [c.strip() for c in chunks if c.strip()]
