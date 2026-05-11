"""
ingestion/embedder.py
=====================
Generates text embeddings natively using HuggingFace Models via sentence-transformers.
"""

from __future__ import annotations

import logging
import asyncio
from typing import Any

from sentence_transformers import SentenceTransformer

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class Embedder:
    def __init__(self) -> None:
        self.model_name = settings.EMBEDDING_MODEL
        self.dim = settings.EMBEDDING_DIM
        self.batch_size = settings.EMBEDDING_BATCH_SIZE
        
        logger.info(f"Loading local embedding model: {self.model_name}. This may take a moment...")
        # trust_remote_code=True is required for modern architectures like nomic-ai
        self.model = SentenceTransformer(self.model_name, trust_remote_code=True)
        logger.info("Local embedding model loaded successfully.")

    def _embed_sync(self, texts: list[str]) -> list[list[float]]:
        # This function runs synchronously and will block the thread it runs on.
        vectors = self.model.encode(texts, batch_size=self.batch_size, convert_to_numpy=True)
        # Convert NumPy arrays back to standard Python floats for database storage
        return [v.tolist() for v in vectors]

    async def embed(self, text: str) -> list[float]:
        """Embed a single piece of text."""
        vectors = await asyncio.to_thread(self._embed_sync, [text])
        vector = vectors[0]
        if len(vector) != self.dim:
            raise ValueError(
                f"Embedding dimension mismatch: expected {self.dim}, "
                f"got {len(vector)}. Update EMBEDDING_DIM in settings."
            )
        return vector

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """
        Embed multiple texts natively utilizing a threadpool to avoid blocking FastAPI.
        """
        logger.debug(f"Queuing native embedding for {len(texts)} chunks...")
        vectors = await asyncio.to_thread(self._embed_sync, texts)
        logger.debug(f"Completed embedding {len(texts)} chunks natively.")
        return vectors
