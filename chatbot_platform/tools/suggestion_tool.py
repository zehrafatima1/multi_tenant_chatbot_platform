from pydantic import BaseModel, Field
from core.tool_registry import BaseTool
from typing import List

class SuggestionSchema(BaseModel):
    current_interest: str = Field(..., description="The item or topic the user is currently asking about")

class SuggestionTool(BaseTool):
    name = "suggestion_tool"
    description = "Suggest related products or services based on what the user is currently interested in."
    args_schema = SuggestionSchema

    async def run(self, tenant_id: str, current_interest: str) -> str:
        # In production: This could query a 'products' table or a recommendation engine
        # For MVP: Simple logic based on keywords
        suggestions = {
            "pricing": ["Enterprise Plan", "Annual Discount", "Custom Quote"],
            "setup": ["Onboarding Service", "Developer API Documentation"],
            "default": ["Newsletter Subscription", "Community Forum"]
        }
        
        relevant = suggestions.get(current_interest.lower(), suggestions["default"])
        return f"Based on your interest in {current_interest}, you might also find these helpful: {', '.join(relevant)}."