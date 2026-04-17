"""
tools/base_tool.py
==================
Abstract base class every tool must implement.

To create a new tool:
  1. Subclass BaseTool
  2. Set name, description, and args_schema (a Pydantic model)
  3. Implement execute()
  4. Register it in ToolRegistry.build_default()
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class BaseTool(ABC):
    name: str
    description: str
    args_schema: type[BaseModel]

    # ------------------------------------------------------------------
    # Public API (called by the agent)
    # ------------------------------------------------------------------

    async def execute(self, tenant_id: str, input_data: dict[str, Any]) -> str:
        """
        Validate input against args_schema, then call run().
        Returns a string observation fed back to the agent.
        """
        validated = self.args_schema.model_validate(input_data)
        return await self.run(tenant_id=tenant_id, **validated.model_dump())

    @abstractmethod
    async def run(self, tenant_id: str, **kwargs: Any) -> str:
        """
        Tool-specific business logic.
        Always return a plain-text string (the agent reads it as an observation).
        """

    # ------------------------------------------------------------------
    # Schema for the LLM
    # ------------------------------------------------------------------

    def schema(self) -> dict[str, Any]:
        """OpenAI function-calling compatible schema."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.args_schema.model_json_schema(),
        }
