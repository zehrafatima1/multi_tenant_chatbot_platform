from pydantic import BaseModel, Field
from core.tool_registry import BaseTool
import datetime

class BookingSchema(BaseModel):
    date_time: str = Field(..., description="The requested ISO format date and time for the booking")
    service_type: str = Field(..., description="The type of service or meeting being booked")

class BookingTool(BaseTool):
    name = "booking_tool"
    description = "Use this to schedule appointments or meetings for the user."
    args_schema = BookingSchema

    async def run(self, tenant_id: str, date_time: str, service_type: str) -> str:
        # Mocking external API call to Google Calendar
        # In production: await google_cal_client.create_event(calendar_id=tenant_id, ...)
        booking_id = f"BK-{datetime.datetime.now().strftime('%s')}"
        return (
            f"Confirmed: Your {service_type} is scheduled for {date_time}. "
            f"Reference ID: {booking_id}. A calendar invite has been sent."
        )