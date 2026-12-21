import html
import logging
import smtplib
from email.message import EmailMessage
from typing import Tuple

from app.config import settings

logger = logging.getLogger(__name__)


def send_account_status_email(
    to_email: str,
    merchant_name: str,
    store_name: str | None,
    is_active: bool,
) -> Tuple[bool, str]:
    """Send an SMTP notification email when a merchant account is activated or suspended."""
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        note = "SMTP credentials are not configured in backend/.env"
        logger.warning("Skipping email to %s: %s", to_email, note)
        return False, note

    sender_email = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
    store_label = store_name or "your Merchant Bazaar store"
    safe_name = html.escape(merchant_name)
    safe_store = html.escape(store_label)
    login_url = f"{settings.FRONTEND_URL.rstrip('/')}/login"

    if is_active:
        subject = "Merchant Bazaar — Your Account is Now Active"
        headline = "Account Activated"
        body_text = (
            f"Hi {merchant_name},\n\n"
            f"Your Merchant Bazaar account for {store_label} has been approved and activated by the Super Admin.\n"
            f"You can now sign in and access your Seller Dashboard:\n{login_url}\n\n"
            f"Regards,\n{settings.SMTP_FROM_NAME}"
        )
        accent_bg = "#FEF3C7"
        accent_text = "#92400E"
        status_label = "Active"
        cta_html = (
            f'<p style="margin:24px 0 0 0;">'
            f'<a href="{login_url}" style="display:inline-block;background:#F5B700;color:#111827;'
            f'text-decoration:none;font-weight:700;padding:12px 22px;border-radius:8px;">'
            f'Open Seller Dashboard</a></p>'
        )
    else:
        subject = "Merchant Bazaar — Account Status Update (Suspended)"
        headline = "Account Suspended"
        body_text = (
            f"Hi {merchant_name},\n\n"
            f"Your Merchant Bazaar account for {store_label} has been suspended by the Super Admin.\n"
            f"Dashboard access is currently disabled. Please contact support if you need assistance.\n\n"
            f"Regards,\n{settings.SMTP_FROM_NAME}"
        )
        accent_bg = "#FEE2E2"
        accent_text = "#991B1B"
        status_label = "Suspended"
        cta_html = ""

    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;background:#F8FAFC;padding:32px 16px;color:#111827;">
      <div style="max-width:520px;margin:0 auto;background:#FFFFFF;border:1px solid #E5E7EB;border-radius:14px;padding:28px;">
        <div style="font-size:18px;font-weight:800;margin-bottom:16px;">
          Merchant<span style="color:#F5B700;">Bazaar</span>
        </div>
        <span style="display:inline-block;background:{accent_bg};color:{accent_text};font-size:12px;font-weight:700;padding:4px 10px;border-radius:9999px;margin-bottom:12px;">
          {status_label}
        </span>
        <h2 style="margin:0 0 10px 0;font-size:20px;color:#111827;">{headline}</h2>
        <p style="margin:0 0 12px 0;font-size:14px;line-height:1.6;color:#4B5563;">
          Hi {safe_name},
        </p>
        <p style="margin:0;font-size:14px;line-height:1.6;color:#4B5563;">
          {"Your merchant account for <strong>" + safe_store + "</strong> has been approved and activated. You can now access your Seller Dashboard." if is_active else "Your merchant account for <strong>" + safe_store + "</strong> has been suspended by the Super Admin. Dashboard access is currently paused."}
        </p>
        {cta_html}
        <p style="margin:24px 0 0 0;font-size:12px;color:#6B7280;border-top:1px solid #E5E7EB;padding-top:14px;">
          &copy; {html.escape(settings.SMTP_FROM_NAME)}
        </p>
      </div>
    </div>
    """

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{sender_email}>"
    msg["Reply-To"] = sender_email
    msg["To"] = to_email
    msg.set_content(body_text)
    msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True, f"Notification email sent to {to_email}"
    except Exception as exc:
        logger.error("Failed to send SMTP email to %s: %s", to_email, exc)
        return False, f"SMTP error: {exc}"
