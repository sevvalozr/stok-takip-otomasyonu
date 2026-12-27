from email.message import EmailMessage

import aiosmtplib

from app.core.config import get_settings


class EmailDeliveryError(Exception):
    """E-posta SMTP sunucusuna teslim edilemedi."""


async def send_email(recipient: str, subject: str, body: str) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    password = settings.smtp_password
    try:
        await aiosmtplib.send(
            message,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            start_tls=settings.smtp_starttls,
            username=settings.smtp_username,
            password=password.get_secret_value() if password else None,
            timeout=10,
        )
    except (aiosmtplib.SMTPException, OSError) as error:
        raise EmailDeliveryError(type(error).__name__) from error
