from pydantic import BaseModel, Field, EmailStr
from tools.base_tool import BaseTool
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import Lead  # assuming you have this

class LeadSchema(BaseModel):
    name: str = Field(..., description="Full name of the lead")
    email: EmailStr = Field(..., description="Valid email address of the lead")
    message: str = Field(..., description="The specific interest or question the lead has")

class LeadTool(BaseTool):
    name = "lead_tool"
    description = "Use this to capture contact information when a user expresses interest in a product or service."
    args_schema = LeadSchema

    def __init__(self, db_session: AsyncSession):
        self.db_session = db_session

    async def run(self, tenant_id: str, input: dict) -> dict:
        try:
            name = input.get("name")
            email = input.get("email")
            message = input.get("message")

            lead = Lead(
                tenant_id=tenant_id,
                name=name,
                email=email,
                message=message
            )

            self.db_session.add(lead)
            await self.db_session.commit()

            return {
                "status": "success",
                "content": f"Lead captured for {name}"
            }

        except Exception as e:
            await self.db_session.rollback()
            return {
                "status": "error",
                "content": str(e)
            }