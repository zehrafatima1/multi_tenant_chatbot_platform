"""
ingestion/embedder.py
=====================
Generates text embeddings via an OpenAI-compatible /embeddings endpoint.
Works with LM Studio, Ollama, or OpenAI cloud.
"""

from __future__ import annotations

import logging
from typing import Any

from openai import AsyncOpenAI

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class Embedder:
    def __init__(self) -> None:
        self.client = AsyncOpenAI(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL,
        )
        self.model = settings.EMBEDDING_MODEL
        self.dim = settings.EMBEDDING_DIM
        self.batch_size = settings.EMBEDDING_BATCH_SIZE

    async def embed(self, text: str) -> list[float]:
        """Embed a single piece of text."""
        response = await self.client.embeddings.create(
            model=self.model,
            input=text,
        )
        vector = response.data[0].embedding
        if len(vector) != self.dim:
            raise ValueError(
                f"Embedding dimension mismatch: expected {self.dim}, "
                f"got {len(vector)}. Update EMBEDDING_DIM in settings."
            )
        return vector

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Embed multiple texts efficiently in batches.
        Returns vectors in the same order as the input.
        """
        all_vectors: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            response = await self.client.embeddings.create(
                model=self.model,
                input=batch,
            )
            # response.data is already sorted by index
            batch_vectors = [item.embedding for item in sorted(response.data, key=lambda x: x.index)]
            all_vectors.extend(batch_vectors)
            logger.debug("Embedded batch %d/%d", i + len(batch), len(texts))
        return all_vectors
