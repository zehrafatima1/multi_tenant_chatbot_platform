"""
services/email_service.py
=========================
Handles sending HTML emails. When tenant has a verified custom domain,
emails will be sent from the tenant domain and signed with DKIM.
"""

import smtplib
import asyncio
import logging
from email.message import EmailMessage
import uuid
from datetime import datetime, timedelta
from typing import Optional, List
import dkim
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

    def _recipients(self, to_email: str, cc_email: Optional[str]) -> List[str]:
        recipients = [to_email]
        if cc_email:
            recipients.extend([c.strip() for c in cc_email.split(",") if c.strip()])
        return recipients

    def _send_via_smtp(self, raw_message_bytes: bytes, mail_from: str, rcpt_list: List[str]) -> None:
        """Helper: connect and send raw message bytes via SMTP."""
        try:
            logger.info("Connecting to SMTP server %s:%s...", self.host, self.port)
            if self.port == 465:
                server = smtplib.SMTP_SSL(self.host, self.port)
                server.ehlo()
            else:
                server = smtplib.SMTP(self.host, self.port)
                server.ehlo()
                server.starttls()
                server.ehlo()
            server.login(self.user, self.password)
            server.sendmail(mail_from, rcpt_list, raw_message_bytes)
            server.quit()
            logger.info("Email sent to %s", rcpt_list)
        except Exception as e:
            logger.error("Failed to send email to %s: %s", rcpt_list, str(e))

    def _sign_with_dkim(self, raw_bytes: bytes, selector: str, domain: str, private_key_pem: str) -> bytes:
        """
        Sign raw email bytes with dkimpy and return signed message bytes.
        dkim.sign expects bytes and returns the DKIM-Signature header bytes which should be prepended.
        """
        # ensure header names passed as bytes
        headers = [b"From", b"To", b"Subject", b"Date", b"Message-ID"]
        sig = dkim.sign(
            message=raw_bytes,
            selector=selector.encode("utf-8"),
            domain=domain.encode("utf-8"),
            privkey=private_key_pem.encode("utf-8"),
            include_headers=headers
        )
        # Prepend the signature header
        return sig + raw_bytes

    def _prepare_message(self, mail_from: str, to_email: str, subject: str, html_body: str, cc_email: Optional[str], ics_attachment: Optional[str], reply_to: Optional[str], from_name: Optional[str]) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = subject
        if from_name:
            msg["From"] = f"{from_name} <{mail_from}>"
        else:
            msg["From"] = mail_from
        msg["To"] = to_email
        if cc_email:
            msg["Cc"] = cc_email
        if reply_to:
            msg["Reply-To"] = reply_to

        msg.set_content("Please enable HTML to view this email.")
        msg.add_alternative(html_body, subtype="html")

        if ics_attachment:
            msg.add_attachment(
                ics_attachment.encode("utf-8"),
                maintype="text",
                subtype="calendar",
                params={"method": "REQUEST", "name": "invite.ics"}
            )
        return msg

    async def send_email(self, to_email: str, subject: str, html_body: str, cc_email: Optional[str] = None, ics_attachment: Optional[str] = None, reply_to: Optional[str] = None, from_name: Optional[str] = None, tenant: Optional[object] = None) -> None:
        """
        Asynchronously send email. If tenant is provided and tenant.domain_verified True,
        send from tenant custom domain and sign with DKIM using tenant.dkim_private_key.
        Fallback: platform email + Reply-To tenant.booking_email (silent fallback).
        """
        await asyncio.to_thread(self._send_email_sync, to_email, subject, html_body, cc_email, ics_attachment, reply_to, from_name, tenant)

    def _send_email_sync(self, to_email: str, subject: str, html_body: str, cc_email: Optional[str], ics_attachment: Optional[str], reply_to: Optional[str], from_name: Optional[str], tenant: Optional[object]) -> None:
        if not self.is_configured():
            logger.warning("SMTP is not fully configured. Skipping email to %s", to_email)
            return

        # Default: platform from address
        mail_from = self.from_email
        use_dkim = False
        dkim_selector = None
        dkim_private = None
        dkim_domain = None

        # If tenant provided and verified, use tenant sending domain and sign
        if tenant and getattr(tenant, "domain_verified", False) and getattr(tenant, "custom_sending_domain", None):
            # Use tenant booking_email if present else a default local-part
            if getattr(tenant, "booking_email", None):
                mail_from = tenant.booking_email
            else:
                mail_from = f"noreply@{tenant.custom_sending_domain}"
            use_dkim = bool(getattr(tenant, "dkim_private_key", None) and getattr(tenant, "dkim_selector", None))
            dkim_selector = tenant.dkim_selector
            dkim_private = tenant.dkim_private_key
            dkim_domain = tenant.custom_sending_domain
        else:
            # fallback: set Reply-To to tenant booking_email if available
            if tenant and getattr(tenant, "booking_email", None) and not reply_to:
                reply_to = tenant.booking_email

        msg = self._prepare_message(mail_from, to_email, subject, html_body, cc_email, ics_attachment, reply_to, from_name)

        # Ensure Message-ID and Date headers exist for stable DKIM signing
        if "Message-ID" not in msg:
            msg_id = f"<{uuid.uuid4().hex}@{(dkim_domain or self.from_email).split('@')[-1]}>"
            msg["Message-ID"] = msg_id
        if "Date" not in msg:
            msg["Date"] = datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S +0000")

        raw_bytes = msg.as_bytes()

        if use_dkim and dkim_selector and dkim_private and dkim_domain:
            try:
                signed = self._sign_with_dkim(raw_bytes, dkim_selector, dkim_domain, dkim_private)
                self._send_via_smtp(signed, mail_from, self._recipients(to_email, cc_email))
                return
            except Exception as e:
                # Signing failure should not stop sending — fallback to unsigned send and log
                logger.exception("DKIM signing failed, falling back to unsigned send: %s", str(e))

        # fallback unsigned send
        self._send_via_smtp(raw_bytes, mail_from, self._recipients(to_email, cc_email))


    # update existing helpers to accept tenant param where relevant
    async def send_booking_confirmation(
        self, 
        customer_name: str, 
        customer_email: str, 
        service_type: str, 
        scheduled_dt: str, 
        reference: str, 
        tenant_name: str = "Our Team",
        scheduled_datetime: Optional[datetime] = None,
        reply_to: Optional[str] = None,
        tenant: Optional[object] = None
    ) -> None:
        """Formats and sends the booking confirmation email (supports tenant for custom domain)."""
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
            cc_email=(tenant.booking_email if tenant and getattr(tenant, "booking_email", None) else None),
            ics_attachment=ics_content,
            reply_to=reply_to,
            from_name=tenant_name,
            tenant=tenant
        )

    async def send_support_ticket_confirmation(self, customer_email: str, issue_description: str, priority: str, reference: str, tenant_name: str = "Our Team", reply_to: Optional[str] = None, tenant: Optional[object] = None) -> None:
        """Formats and sends the support ticket confirmation email (supports tenant)."""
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
        await self.send_email(customer_email, subject, html_body, reply_to=reply_to, from_name=tenant_name, tenant=tenant)
