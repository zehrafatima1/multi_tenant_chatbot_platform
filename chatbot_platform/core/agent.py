import json
import groq
from typing import List, Dict
from core.tool_registry import ToolRegistry
from core.prompts import SYSTEM_PROMPT

class AIAgent:
    def __init__(self, api_key: str, registry: ToolRegistry, model: str = "llama-3.1-8b-instant"):
        self.client = groq.AsyncGroq(api_key=api_key)
        self.registry = registry
        self.model = model
        self.max_iterations = 3

    async def execute(self, tenant_id: str, user_input: str, chat_history: List[Dict] = []) -> str:
        # Prepare the environment
        tool_schemas = json.dumps(self.registry.get_all_schemas(), indent=2)
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT.format(tool_definitions=tool_schemas)},
            *chat_history,
            {"role": "user", "content": user_input}
        ]

        for _ in range(self.max_iterations):
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            try:
                data = json.loads(content)
            except Exception:
                messages.append({
                    "role": "user",
                    "content": "Invalid JSON. Respond ONLY in valid JSON format."
                })
                continue
            action = data.get("action")
            action_input = data.get("action_input")

            # Scenario A: Final Answer reached
            if action == "final_answer":
                return action_input

            # Scenario B: Tool Call
            tool = self.registry.get_tool(action)
            if not tool:
                observation = f"Error: Tool '{action}' not found."
                action_input = action_input or {}
                try:
                    validated_input = tool.args_schema(**action_input)
                    observation = await tool.run(
                        tenant_id=tenant_id,
                        **validated_input.dict()
                    )
                except Exception as e:
                    observation = f"Error executing tool: {str(e)}"
            # Feed the observation back into the conversation
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": f"Observation: {observation}"})

        return "I'm sorry, I encountered an internal loop limit. Please try again or contact support."