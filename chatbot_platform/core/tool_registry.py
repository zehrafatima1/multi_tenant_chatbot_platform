"""
core/tool_registry.py
=====================
Registry that maps tool names → tool instances.
The agent queries this for schemas and dispatches tool calls through it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tools.base_tool import BaseTool


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        self._tools.pop(name, None)

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def all_tools(self) -> list[BaseTool]:
        return list(self._tools.values())

    def get_schemas(self) -> list[dict[str, Any]]:
        """Return OpenAI-compatible function schemas for all registered tools."""
        return [tool.schema() for tool in self._tools.values()]

    # ------------------------------------------------------------------
    # Factory helper
    # ------------------------------------------------------------------

    @classmethod
    def build_default(cls, db_session: Any, embedder: Any) -> ToolRegistry:
        """
        Convenience factory that wires up the standard set of tools.
        Called once per request from FastAPI deps.
        """
        from tools.qna_tool import QnATool
        from tools.lead_tool import LeadTool
        from tools.booking_tool import BookingTool
        from tools.suggestion_tool import SuggestionTool
        from tools.support_tool import SupportTool

        registry = cls()
        registry.register(QnATool(db_session=db_session, embedder=embedder))
        registry.register(LeadTool(db_session=db_session))
        registry.register(BookingTool(db_session=db_session))
        registry.register(SuggestionTool(db_session=db_session, embedder=embedder))
        registry.register(SupportTool(db_session=db_session))
        return registry
