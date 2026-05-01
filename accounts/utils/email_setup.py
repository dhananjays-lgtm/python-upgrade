"""
accounts/utils/email_setup.py

Sends email via SMTP.

Priority order for config:
  1. Active EmailConfig record in DB (apts_emailconfig table)
  2. Environment variables: MAIL_USER, MAIL_PASS, EMAIL_HOST, EMAIL_PORT, etc.

Supports both plain text and HTML emails.
"""

import logging
import os

from django.conf import settings
from django.core.mail import EmailMessage, get_connection

logger = logging.getLogger(__name__)


def _get_email_config() -> dict:
    """
    Returns SMTP config dict.
    Priority: DB EmailConfig → .env variables → Django settings fallback.
    """
    # 1. Try DB config
    try:
        from configure.models import EmailConfig
        config = EmailConfig.objects.filter(is_active=True).first()
        if config and config.email_host and config.email_host_user:
            logger.debug("Email: using DB config (host=%s, user=%s)", config.email_host, config.email_host_user)
            return {
                "host":     config.email_host,
                "port":     int(config.email_port or 587),
                "username": config.email_host_user,
                "password": config.email_host_password,
                "use_tls":  bool(config.use_tls),
                "use_ssl":  bool(config.use_ssl),
                "from_email": config.default_from_email or config.email_host_user,
            }
    except Exception as exc:
        logger.warning("Email: DB config lookup failed: %s", exc)

    # 2. Try .env / environment variables
    mail_user = os.getenv("MAIL_USER", "").strip()
    mail_pass = os.getenv("MAIL_PASS", "").strip()
    email_host = os.getenv("EMAIL_HOST", "smtp.office365.com").strip()
    email_port = int(os.getenv("EMAIL_PORT", "587"))
    use_tls    = os.getenv("EMAIL_USE_TLS", "True").strip().lower() in ("true", "1", "yes")
    use_ssl    = os.getenv("EMAIL_USE_SSL", "False").strip().lower() in ("true", "1", "yes")

    if mail_user and mail_pass:
        logger.debug("Email: using .env config (host=%s, user=%s)", email_host, mail_user)
        return {
            "host":       email_host,
            "port":       email_port,
            "username":   mail_user,
            "password":   mail_pass,
            "use_tls":    use_tls,
            "use_ssl":    use_ssl,
            "from_email": mail_user,
        }

    # 3. Fallback to Django settings (set in settings.py)
    logger.warning("Email: no DB or .env config found — falling back to Django settings")
    return {
        "host":       getattr(settings, "EMAIL_HOST", "smtp.office365.com"),
        "port":       int(getattr(settings, "EMAIL_PORT", 587)),
        "username":   getattr(settings, "EMAIL_HOST_USER", ""),
        "password":   getattr(settings, "EMAIL_HOST_PASSWORD", ""),
        "use_tls":    getattr(settings, "EMAIL_USE_TLS", True),
        "use_ssl":    getattr(settings, "EMAIL_USE_SSL", False),
        "from_email": getattr(settings, "DEFAULT_FROM_EMAIL", ""),
    }


def send_email(to_email: str, subject: str, message: str, html_message: str = None) -> str:
    """
    Send an email.

    Args:
        to_email:     Recipient email address
        subject:      Email subject
        message:      Plain text body (fallback)
        html_message: HTML body (optional — used if provided)

    Returns:
        "Email sent successfully" or error string
    """
    if not to_email or len(to_email) < 5:
        logger.warning("Email: invalid recipient address: %s", to_email)
        return "Invalid recipient email address"

    cfg = _get_email_config()

    if not cfg["username"] or not cfg["password"]:
        logger.error(
            "Email: SMTP credentials missing. "
            "Set MAIL_USER and MAIL_PASS in .env or add an active EmailConfig in the DB."
        )
        return "Email credentials not configured"

    try:
        connection = get_connection(
            backend="django.core.mail.backends.smtp.EmailBackend",
            host=cfg["host"],
            port=cfg["port"],
            username=cfg["username"],
            password=cfg["password"],
            use_tls=cfg["use_tls"],
            use_ssl=cfg["use_ssl"],
            fail_silently=False,
        )

        email = EmailMessage(
            subject=subject,
            body=html_message if html_message else message,
            from_email=f"Lifecykul <{cfg['from_email']}>",
            to=[to_email],
            connection=connection,
        )

        if html_message:
            email.content_subtype = "html"  # send as HTML

        email.send()
        logger.info("Email sent successfully to %s", to_email)
        return "Email sent successfully"

    except Exception as exc:
        logger.error("Email sending failed to %s: %s", to_email, exc)
        return f"Email sending failed: {exc}"
