from core.agent import AIAgent
from core.memory import RedisMemory

class ChatService:
    def __init__(self, agent: AIAgent, memory: RedisMemory):
        self.agent = agent
        self.memory = memory

    async def handle_chat(self, tenant_id: str, session_id: str, user_message: str) -> str:
        # 1. Fetch History from Redis
        history = await self.memory.get_history(tenant_id, session_id)

        # 2. Execute Agent Loop (Agent will use history for context)
        # Note: We pass the history as a list of dicts directly to Groq
        ai_response = await self.agent.execute(
            tenant_id=tenant_id, 
            user_input=user_message, 
            chat_history=history
        )

        # 3. Persist the new Turn (User + AI)
        await self.memory.add_message(tenant_id, session_id, "user", user_message)
        await self.memory.add_message(tenant_id, session_id, "assistant", ai_response)

        return ai_response