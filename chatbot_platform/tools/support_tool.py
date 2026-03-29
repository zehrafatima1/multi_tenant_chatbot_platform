from pydantic import BaseModel, Field
from core.tool_registry import BaseTool

class SupportSchema(BaseModel):
    issue_description: str = Field(..., description="A detailed summary of the user's problem")
    priority: str = Field("medium", description="Priority level: low, medium, high")

class SupportTool(BaseTool):
    name = "support_tool"
    description = "Use this when you cannot answer a question or when a user asks for a human agent or technical support."
    args_schema = SupportSchema

    async def run(self, tenant_id: str, issue_description: str, priority: str) -> str:
        # Simulate ticket creation in a system like Zendesk or a local DB
        ticket_id = f"TKT-{tenant_id[:4].upper()}-99"
        # Simulate email trigger
        # await email_service.send(to="support@company.com", body=issue_description)
        
        return (
            f"I've created a support ticket ({ticket_id}) with {priority} priority. "
            "A member of our team will contact you via email shortly."
        )