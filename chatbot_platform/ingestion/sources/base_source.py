"""
ingestion/sources/base_source.py
=================================
Abstract contract for all ingestion sources.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SourceItem:
    text: str
    source_name: str   # URL or filename
    source_type: str   # 'website' | 'pdf' | 'policy'


class BaseSource(ABC):
    @abstractmethod
    async def load(self) -> list[SourceItem]:
        """
        Load and return raw text items from the source.
        Must not raise on empty content — return [] instead.
        """
