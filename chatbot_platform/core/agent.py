"""
core/agent.py
=============
Enterprise graph-node agent for qbot-CaaS.

Flow (state machine — each node has a deterministic exit condition):

  ┌─────────┐
  │  PARSE  │  Classify intent + extract any slots already present
  └────┬────┘
       │
  ┌────▼──────┐
  │  COLLECT  │  Ask for any required fields still missing
  └────┬──────┘  (skipped when all slots already filled)
       │
  ┌────▼──────┐
  │ VALIDATE  │  Lightweight business-logic check before tool call
  └────┬──────┘
       │
  ┌────▼──────┐
  │  EXECUTE  │  Call the appropriate tool
  └────┬──────┘
       │
  ┌────▼──────────┐
  │  FINAL_ANSWER │  Format and return response to user
  └───────────────┘

Why this beats a bare ReAct loop
  - Each node succeeds or fails independently; no iteration budget wasted
  - Missing-slot collection is one targeted LLM call, not a loop
  - Weak local models (Qwen 3 VL 4B) don't need to chain 5+ steps on their own
  - "Agent exhausted" error is impossible — every path reaches FINAL_ANSWER
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any

from openai import APIError, AsyncOpenAI

from config.settings import get_settings
from core.prompts import DEFAULT_SYSTEM_INSTRUCTIONS
from core.tool_registry import ToolRegistry

logger = logging.getLogger(__name__)
settings = get_settings()

_JSON_RE = re.compile(r"\{.*?\}", re.DOTALL)


# ---------------------------------------------------------------------------
# Intent classification
# ---------------------------------------------------------------------------

class Intent(str, Enum):
    QNA       = "qna"        # factual question → qna_tool
    BOOKING   = "booking"    # appointment request → booking_tool
    LEAD      = "lead"       # buying/contact intent → lead_tool
    SUPPORT   = "support"    # unresolved issue → support_tool
    CHITCHAT  = "chitchat"   # general conversation, no tool needed


# Slots required before each transactional tool can fire
_REQUIRED_SLOTS: dict[Intent, list[str]] = {
    Intent.BOOKING: ["customer_name", "customer_email", "service_type", "scheduled_at"],
    Intent.LEAD:    ["name", "email"],
    Intent.SUPPORT: ["customer_email"],   # We need their email to actually contact them back!
    Intent.QNA:     [],
    Intent.CHITCHAT: [],
}


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

@dataclass
class AgentState:
    """Carries all context through the node pipeline for a single turn."""
    tenant_id:   str
    user_input:  str
    history:     list[dict[str, str]]

    # Filled by PARSE node
    intent:      Intent | None = None
    slots:       dict[str, Any] = field(default_factory=dict)

    # Filled by COLLECT node (clarification question to ask user)
    clarification: str | None = None

    # Filled by EXECUTE node
    tool_result: str | None = None

    # Final response
    answer:      str | None = None


# ---------------------------------------------------------------------------
# AIAgent
# ---------------------------------------------------------------------------

class AIAgent:
    def __init__(
        self,
        registry: ToolRegistry,
        *,
        bot_name: str = "Assistant",
        org_name: str = "our company",
        system_instructions: str | None = None,
    ) -> None:
        self.client = AsyncOpenAI(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL,
        )
        self.registry    = registry
        self.model       = settings.LLM_MODEL
        self.temperature = settings.LLM_TEMPERATURE
        self.max_tokens  = settings.LLM_MAX_TOKENS
        self.bot_name    = bot_name
        self.org_name    = org_name
        self.system_instructions = system_instructions or DEFAULT_SYSTEM_INSTRUCTIONS

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def execute(
        self,
        tenant_id: str,
        user_input: str,
        chat_history: list[dict[str, str]] | None = None,
    ) -> str:
        state = AgentState(
            tenant_id=tenant_id,
            user_input=user_input,
            history=chat_history or [],
        )

        # Graph execution — nodes run in order; each may short-circuit
        await self._node_parse(state)
        logger.info("[PARSE] intent=%s slots=%s", state.intent, list(state.slots.keys()))

        await self._node_collect(state)
        if state.clarification:
            # Ask the user for missing info — skip EXECUTE entirely
            logger.info("[COLLECT] asking user for missing slots")
            return state.clarification

        await self._node_validate(state)
        if state.answer:
            # Validation produced an inline answer (e.g. invalid email format)
            return state.answer

        await self._node_execute(state)
        await self._node_final_answer(state)

        return state.answer or self._fallback()

    # ------------------------------------------------------------------
    # Node: PARSE
    # ------------------------------------------------------------------
    # Asks the LLM to classify intent and extract slots in one shot.
    # Uses a structured prompt with a strict JSON schema — no tool loop.
    # ------------------------------------------------------------------

    async def _node_parse(self, state: AgentState) -> None:
        system = self._base_system()
        prompt = f"""\
Analyse the user message below and return a JSON object with exactly these keys:

{{
  "intent": "<qna|booking|lead|support|chitchat>",
  "slots": {{
    // For booking: customer_name, customer_email, service_type, scheduled_at (ISO-8601 or natural language)
    // For lead:    name, email, message (optional)
    // For support: issue_description (optional, defaults to user message)
    // For qna/chitchat: leave empty {{}}
  }},
  "query": "<the user's question or topic — used for knowledge-base search>"
}}

Rules:
- intent MUST be one of: qna, booking, lead, support, chitchat
- INTENT DEFINITIONS: 
  * "support": user explicitly asks for help, has a technical issue, or requests human assistance.
  * "lead": user expresses sales interest, business inquiry, or leaves generic contact info for outreach.
  * "booking": user wants to schedule an appointment.
  * "qna": user asks a question about the business.
  * "chitchat": casual greetings.
- Look at the chat history! Extract and carry over ALL previously mentioned slots (name, email, service_type etc.) into the JSON so you don't forget them.
- query should be a clean paraphrase of what the user wants to know
- Respond with JSON ONLY — no prose, no markdown fences

User message: {json.dumps(state.user_input)}
"""
        raw = await self._llm([
            {"role": "system", "content": system},
            *state.history[-6:],   # last 3 turns for context
            {"role": "user", "content": prompt},
        ])
        data = self._extract_json(raw)

        if data and "intent" in data:
            try:
                state.intent = Intent(data["intent"])
            except ValueError:
                state.intent = Intent.QNA
            state.slots = data.get("slots") or {}
            # Normalise: query goes into slots["query"] for qna_tool
            if "query" in data:
                state.slots.setdefault("query", data["query"])
        else:
            # Fallback — treat as Q&A with raw user input as query
            logger.warning("[PARSE] failed to classify; defaulting to qna")
            state.intent = Intent.QNA
            state.slots  = {"query": state.user_input}

    # ------------------------------------------------------------------
    # Node: COLLECT
    # ------------------------------------------------------------------
    # Checks required slots; if any are missing, generates a friendly
    # question for the user. Sets state.clarification if blocking.
    # ------------------------------------------------------------------

    async def _node_collect(self, state: AgentState) -> None:
        required = _REQUIRED_SLOTS.get(state.intent, [])
        missing  = [s for s in required if not state.slots.get(s)]

        if not missing:
            return   # all slots present

        # Generate a natural clarification question
        system = self._base_system()
        prompt = f"""\
You are collecting information to help the user with a "{state.intent.value}" request.
The user has provided: {json.dumps(state.slots)}
Still missing: {json.dumps(missing)}

Write a single, friendly question that asks for all the missing information at once.
Keep it conversational and concise.
Respond with ONLY the question text — no JSON, no preamble.
"""
        raw = await self._llm([
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ])
        state.clarification = (raw or "").strip() or (
            f"Could you please provide the following: {', '.join(missing)}?"
        )

    # ------------------------------------------------------------------
    # Node: VALIDATE
    # ------------------------------------------------------------------
    # Lightweight business-logic guard before tool execution.
    # Sets state.answer for inline rejections (no tool call needed).
    # ------------------------------------------------------------------

    async def _node_validate(self, state: AgentState) -> None:
        if state.intent == Intent.BOOKING:
            email = state.slots.get("customer_email", "")
            if email and not re.match(r"[^@]+@[^@]+\.[^@]+", email):
                state.answer = (
                    f"The email address '{email}' doesn't look valid. "
                    "Could you double-check it?"
                )
                return

        if state.intent == Intent.LEAD:
            email = state.slots.get("email", "")
            if email and not re.match(r"[^@]+@[^@]+\.[^@]+", email):
                state.answer = (
                    f"The email address '{email}' doesn't look valid. "
                    "Could you double-check it?"
                )

    # ------------------------------------------------------------------
    # Node: EXECUTE
    # ------------------------------------------------------------------
    # Maps intent → tool and calls it. Handles chitchat with a direct
    # LLM response (no tool needed).
    # ------------------------------------------------------------------

    async def _node_execute(self, state: AgentState) -> None:
        intent = state.intent

        if intent == Intent.CHITCHAT:
            # Pure LLM response — no tool
            raw = await self._llm([
                {"role": "system", "content": self._base_system()},
                *state.history[-8:],
                {"role": "user", "content": state.user_input},
            ])
            state.tool_result = (raw or "").strip()
            return

        if intent == Intent.QNA:
            result = await self._run_tool(
                state,
                "qna_tool",
                {"query": state.slots.get("query", state.user_input)},
            )
            state.tool_result = result
            return

        if intent == Intent.BOOKING:
            result = await self._run_tool(state, "booking_tool", {
                "customer_name":  state.slots.get("customer_name", ""),
                "customer_email": state.slots.get("customer_email", ""),
                "service_type":   state.slots.get("service_type", ""),
                "scheduled_at":   state.slots.get("scheduled_at", ""),
                "notes":          state.slots.get("notes", ""),
            })
            state.tool_result = result
            return

        if intent == Intent.LEAD:
            result = await self._run_tool(state, "lead_tool", {
                "name":    state.slots.get("name", ""),
                "email":   state.slots.get("email", ""),
                "message": state.slots.get("message", state.user_input),
            })
            state.tool_result = result
            return

        if intent == Intent.SUPPORT:
            result = await self._run_tool(state, "support_tool", {
                "issue_description": state.slots.get(
                    "issue_description", state.user_input
                ),
                "customer_email": state.slots.get("customer_email") or None,
                "priority":       state.slots.get("priority", "medium"),
            })
            state.tool_result = result
            return

        # Unknown intent — fall through to FINAL_ANSWER with no tool result
        logger.warning("[EXECUTE] unhandled intent=%s", intent)

    # ------------------------------------------------------------------
    # Node: FINAL_ANSWER
    # ------------------------------------------------------------------
    # Synthesises a user-facing response from the tool result.
    # For chitchat the tool_result IS the answer; for tool calls the
    # LLM polishes the raw tool output into a friendly reply.
    # ------------------------------------------------------------------

    async def _node_final_answer(self, state: AgentState) -> None:
        if state.answer:
            return   # already set by VALIDATE

        if not state.tool_result:
            state.answer = (
                "I'm sorry, I couldn't find a specific answer to that. "
                "Feel free to contact us directly and we'll be happy to help!"
            )
            return

        if state.intent == Intent.CHITCHAT:
            # tool_result is already a polished LLM response
            state.answer = state.tool_result
            return

        # For all other intents: let the LLM turn the raw result into a
        # friendly, on-brand reply.
        system = self._base_system()
        prompt = f"""\
Based on the following tool result, write a concise, friendly reply to the user.
Do not repeat raw data verbatim — summarise and be conversational.
If the result indicates a successful action (booking confirmed, lead captured, ticket created),
acknowledge it warmly and confirm the key details.
If the result is knowledge-base content, give a clear, helpful answer.
If the result is empty or says "no results", apologise politely and offer alternative help.

Tool result: {state.tool_result}

User asked: {json.dumps(state.user_input)}

Respond with ONLY the final message to the user — no JSON, no preamble.
"""
        raw = await self._llm([
            {"role": "system", "content": system},
            *state.history[-4:],
            {"role": "user", "content": prompt},
        ])
        state.answer = (raw or "").strip() or state.tool_result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _base_system(self) -> str:
        return (
            f"You are {self.bot_name}, a professional AI assistant for {self.org_name}.\n\n"
            f"{self.system_instructions}"
        )

    async def _llm(self, messages: list[dict]) -> str | None:
        try:
            resp = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            content = resp.choices[0].message.content or ""
            logger.debug("LLM → %.300s", content)
            return content
        except APIError as exc:
            logger.error("LLM API error: %s", exc)
            return None
        except Exception as exc:
            logger.error("Unexpected LLM error: %s", exc)
            return None

    def _extract_json(self, raw: str | None) -> dict | None:
        """Robustly extract the first JSON object from LLM output."""
        if not raw:
            return None
        text = raw.strip()
        # Strip markdown fences
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```\s*$", "", text)
        text = text.strip()
        # Try direct parse
        try:
            result = json.loads(text)
            if isinstance(result, dict):
                return result
        except json.JSONDecodeError:
            pass
        # Extract first {...} block
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                result = json.loads(match.group())
                if isinstance(result, dict):
                    return result
            except json.JSONDecodeError:
                pass
        logger.warning("No valid JSON in LLM output: %.300s", raw)
        return None

    async def _run_tool(
        self,
        state: AgentState,
        tool_name: str,
        input_data: dict,
    ) -> str:
        tool = self.registry.get(tool_name)
        if tool is None:
            logger.error("[EXECUTE] tool not found: %s", tool_name)
            return f"Internal error: tool '{tool_name}' is unavailable."
        try:
            result = await tool.execute(tenant_id=state.tenant_id, input_data=input_data)
            return result if isinstance(result, str) else json.dumps(result)
        except Exception as exc:
            logger.exception("[EXECUTE] tool=%s raised", tool_name)
            return f"Error running {tool_name}: {exc}"

    @staticmethod
    def _fallback() -> str:
        return (
            "I'm sorry, I wasn't able to process your request right now. "
            "Please try again or reach out to our support team."
        )
