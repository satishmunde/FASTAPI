import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from app.core.celery_app import celery_app
from app.core.config import settings

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.email.send_email_otp_task")
def send_email_otp_task(email: str, otp: str) -> bool:
    """Send SMTP Email OTP asynchronously in Celery background worker"""
    logger.info(f"Initiating background SMTP OTP dispatch to {email}")

    if settings.EMAIL_HOST_USER == "your-email@gmail.com" or not settings.EMAIL_HOST_USER:
        logger.warning("EMAIL_HOST_USER is not configured. Printing to terminal.")
        print(f"\n📧 [DEVELOPMENT EMAIL OTP] Email: {email} | OTP: {otp}\n")
        return True

    try:
        # Create message container
        msg = MIMEMultipart()
        msg['From'] = settings.DEFAULT_FROM_EMAIL
        msg['To'] = email
        msg['Subject'] = f"Verification Code: {otp}"

        # HTML Body
        body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; padding: 20px;">
                <h2 style="color: #4F46E5;">Verification Code</h2>
                <p>Use the following secure OTP code to complete your signup/verification:</p>
                <div style="font-size: 24px; font-weight: bold; background-color: #F3F4F6; padding: 15px; border-radius: 8px; text-align: center; display: inline-block; letter-spacing: 2px; color: #4F46E5;">{otp}</div>
                <p style="margin-top: 15px;">This code will expire in 5 minutes.</p>
                <p style="color: #6B7280; font-size: 12px;">If you didn't request this, please ignore this email.</p>
            </body>
        </html>
        """
        msg.attach(MIMEText(body, 'html'))

        # Set up SMTP connection
        server = smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=15)
        if settings.EMAIL_USE_TLS:
            server.starttls()
        
        server.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
        server.send_message(msg)
        server.quit()

        logger.info(f"SMTP Email OTP successfully sent to {email}")
        return True

    except Exception as e:
        logger.exception(f"SMTP Email error dispatching to {email}: {str(e)}")
        return False
