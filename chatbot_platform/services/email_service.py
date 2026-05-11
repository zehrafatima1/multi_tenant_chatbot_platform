"""
services/email_service.py
=========================
Handles securely sending HTML emails via SMTP (e.g. Gmail) in 
the background to prevent blocking the async event loop.
"""

import smtplib
import asyncio
import logging
from email.message import EmailMessage
import uuid
from datetime import datetime, timedelta
from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

class EmailService:
    def __init__(self):
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.user = settings.SMTP_USER
        self.password = settings.SMTP_PASSWORD
        self.from_email = settings.SMTP_FROM or self.user

    def is_configured(self) -> bool:
        """Check if SMTP is fully configured in the environment."""
        return all([self.host, self.port, self.user, self.password])

    def _send_email_sync(self, to_email: str, subject: str, html_body: str, cc_email: str | None = None, ics_attachment: str | None = None, reply_to: str | None = None, from_name: str | None = None) -> None:
        """Synchronously dispatch the email via smtplib."""
        if not self.is_configured():
            logger.warning("SMTP is not fully configured in .env. Skipping email to %s", to_email)
            return

        msg = EmailMessage()
        msg["Subject"] = subject
        if from_name:
            msg["From"] = f"{from_name} <{self.from_email}>"
        else:
            msg["From"] = self.from_email
        msg["To"] = to_email
        if cc_email:
            msg["Cc"] = cc_email
        if reply_to:
            msg["Reply-To"] = reply_to
            
        msg.set_content("Please enable HTML to view this email.")
        msg.add_alternative(html_body, subtype='html')

        if ics_attachment:
            # Add ICS attachment for calendar invite
            msg.add_attachment(
                ics_attachment.encode('utf-8'), 
                maintype='text', 
                subtype='calendar', 
                params={'method': 'REQUEST', 'name': 'invite.ics'}
            )

        try:
            logger.info(f"Connecting to SMTP server {self.host}:{self.port}...")
            if self.port == 465:
                server = smtplib.SMTP_SSL(self.host, self.port)
            else:
                server = smtplib.SMTP(self.host, self.port)
                server.ehlo()
                server.starttls()
            server.login(self.user, self.password)
            server.send_message(msg)
            server.quit()
            logger.info("Email successfully sent to %s", to_email)
        except Exception as e:
            logger.error("Failed to send email to %s: %s", to_email, str(e))

    async def send_email(self, to_email: str, subject: str, html_body: str, cc_email: str | None = None, ics_attachment: str | None = None, reply_to: str | None = None, from_name: str | None = None) -> None:
        """Asynchronously dispatch email via threadpool to avoid blocking FastAPI."""
        await asyncio.to_thread(self._send_email_sync, to_email, subject, html_body, cc_email, ics_attachment, reply_to, from_name)

    async def send_booking_confirmation(
        self, 
        customer_name: str, 
        customer_email: str, 
        service_type: str, 
        scheduled_dt: str, 
        reference: str, 
        tenant_name: str = "Our Team",
        scheduled_datetime: datetime | None = None,
        reply_to: str | None = None
    ) -> None:
        """Formats and sends the booking confirmation email."""
        subject = f"Booking Confirmed: {service_type} with {tenant_name}"
        
        ics_content = None
        if scheduled_datetime:
            end_datetime = scheduled_datetime + timedelta(hours=1)
            dtstart = scheduled_datetime.strftime("%Y%m%dT%H%M%S")
            dtend = end_datetime.strftime("%Y%m%dT%H%M%S")
            dtstamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
            event_uuid = str(uuid.uuid4())
            
            ics_content = "\r\n".join([
                "BEGIN:VCALENDAR",
                "VERSION:2.0",
                "PRODID:-//qbot-CaaS//Booking System//EN",
                "CALSCALE:GREGORIAN",
                "METHOD:REQUEST",
                "BEGIN:VEVENT",
                f"UID:{event_uuid}",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART:{dtstart}",
                f"DTEND:{dtend}",
                f"SUMMARY:{service_type} with {tenant_name}",
                f"DESCRIPTION:Booking Reference: #{reference}\\nName: {customer_name}",
                f"ORGANIZER;CN=\"{tenant_name}\":mailto:{self.from_email}",
                f"ATTENDEE;RSVP=TRUE;CN=\"{customer_name}\":mailto:{customer_email}",
                f"ATTENDEE;RSVP=TRUE;CN=\"{tenant_name}\":mailto:{self.from_email}",
                "STATUS:CONFIRMED",
                "END:VEVENT",
                "END:VCALENDAR"
            ]) + "\r\n"
        html_body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <h2 style="color: #4ade80;">Booking Confirmed! ✅</h2>
                <p>Hi <b>{customer_name}</b>,</p>
                <p>Your appointment has been successfully scheduled. Here are the details:</p>
                <div style="background-color: #f3f4f6; padding: 15px; border-radius: 8px; margin: 15px 0;">
                    <p><b>Service:</b> {service_type}</p>
                    <p><b>Date & Time:</b> {scheduled_dt}</p>
                    <p><b>Booking Reference:</b> #{reference}</p>
                    <p><b>With:</b> {tenant_name}</p>
                </div>
                <p>If you need to make any changes, please reply to this email.</p>
                <br>
                <p>Best regards,<br>{tenant_name}</p>
            </body>
        </html>
        """
        await self.send_email(
            to_email=customer_email,
            subject=subject, 
            html_body=html_body, 
            cc_email=self.from_email, 
            ics_attachment=ics_content,
            reply_to=reply_to,
            from_name=tenant_name
        )

    async def send_support_ticket_confirmation(self, customer_email: str, issue_description: str, priority: str, reference: str, tenant_name: str = "Our Team", reply_to: str | None = None) -> None:
        """Formats and sends the support ticket confirmation email."""
        subject = f"Support Ticket #{reference} Received"
        html_body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <h2 style="color: #3b82f6;">We've received your request! 🎫</h2>
                <p>Hi there,</p>
                <p>This is an automated confirmation that your support ticket has been recorded. Our team will review it shortly!</p>
                <div style="background-color: #f3f4f6; padding: 15px; border-radius: 8px; margin: 15px 0;">
                    <p><b>Ticket Reference:</b> #{reference}</p>
                    <p><b>Priority:</b> {priority.capitalize()}</p>
                    <p><b>Issue Description:</b> <br>{issue_description}</p>
                </div>
                <p>We'll reply to you here as soon as there is an update.</p>
                <br>
                <p>Best regards,<br>{tenant_name} Support Team</p>
            </body>
        </html>
        """
        await self.send_email(customer_email, subject, html_body, reply_to=reply_to, from_name=tenant_name)
