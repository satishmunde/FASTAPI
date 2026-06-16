import smtplib
from email.message import EmailMessage
import asyncio
from app.core.observability.logging import get_logger
from app.core.setup.config import settings

logger = get_logger(__name__)

class EmailService:
    """Core Infrastructure Service for sending emails."""
    
    def __init__(self):
        self.host = getattr(settings, "EMAIL_HOST", None)
        self.port = getattr(settings, "EMAIL_PORT", 587)
        self.user = getattr(settings, "EMAIL_HOST_USER", None)
        self.password = getattr(settings, "EMAIL_HOST_PASSWORD", None)

    def send_sync(self, to_email: str, subject: str, html_body: str) -> bool:
        if not self.host or not self.user:
            logger.warning("SMTP not configured. Skipping email dispatch.", to_email=to_email)
            return True
            
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.user
        msg["To"] = to_email
        msg.set_content(html_body, subtype="html")
        
        try:
            with smtplib.SMTP(self.host, int(self.port)) as server:
                server.starttls()
                server.login(self.user, self.password)
                server.send_message(msg)
            logger.info("Email sent successfully", to_email=to_email, subject=subject)
            return True
        except Exception as e:
            logger.error("Failed to send email", error=str(e), to_email=to_email)
            return False
            
    async def send_async(self, to_email: str, subject: str, html_body: str) -> bool:
        """Run the sync SMTP call in a background thread to avoid blocking the event loop."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.send_sync, to_email, subject, html_body)

email_service = EmailService()
