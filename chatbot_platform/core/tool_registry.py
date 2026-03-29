from typing import Any, Dict, Type, Callable
from pydantic import BaseModel, Field
from abc import ABC, abstractmethod

class BaseTool(ABC):
    name: str
    description: str
    args_schema: Type[BaseModel]

    @abstractmethod
    async def run(self, tenant_id: str, **kwargs) -> Any:
        pass

    def get_tool_schema(self) -> Dict:
        """Returns the JSON schema for the LLM to understand the tool."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.args_schema.model_json_schema()
        }

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, BaseTool] = {}

    def register_tool(self, tool: BaseTool):
        self._tools[tool.name] = tool

    def get_tool(self, name: str) -> BaseTool:
        return self._tools.get(name)

    def get_all_schemas(self) -> list:
        return [tool.get_tool_schema() for tool in self._tools.values()]

# --- Mock Tool for Testing ---
class MockQnASchema(BaseModel):
    query: str = Field(description="The user's question to search in the knowledge base")

class MockQnATool(BaseTool):
    name = "qna_tool"
    description = "Use this to answer questions based on the website or uploaded documents."
    args_schema = MockQnASchema

    async def run(self, tenant_id: str, query: str) -> str:
        return f"[Mock Result for {tenant_id}]: The answer to '{query}' is found in the docs."