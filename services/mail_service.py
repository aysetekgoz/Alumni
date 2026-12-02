"""Outbound mailing service (Out Services integration via Mailtrap SMTP)."""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

logger = logging.getLogger(__name__)


def _load_env_fallback() -> dict[str, str]:
    """Read key=value pairs from project .env when running outside Docker."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        values[key.strip()] = val.strip().strip('"').strip("'")
    return values


class MailService:
    """Service layer wrapper for sending transactional emails via SMTP."""

    def __init__(self) -> None:
        fallback = _load_env_fallback()
        self.host = os.getenv("MAIL_HOST") or fallback.get("MAIL_HOST", "live.smtp.mailtrap.io")
        self.port = int(os.getenv("MAIL_PORT") or fallback.get("MAIL_PORT", "587"))
        self.username = os.getenv("MAIL_USERNAME") or fallback.get("MAIL_USERNAME", "")
        self.password = os.getenv("MAIL_PASSWORD") or fallback.get("MAIL_PASSWORD", "")
        self.sender = os.getenv("MAIL_FROM") or fallback.get("MAIL_FROM", "hello@demomailtrap.co")
        self.redirect_to = (os.getenv("MAIL_REDIRECT") or fallback.get("MAIL_REDIRECT", "")).strip()

    def send_email(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: str | None = None,
    ) -> dict[str, str]:
        """Send an email through the configured Mailtrap SMTP server."""
        if not self.username or not self.password:
            raise RuntimeError("MAIL_USERNAME ve MAIL_PASSWORD ortam değişkenleri tanımlı olmalıdır.")

        target_email = self.redirect_to or to_email
        target_subject = f"[Redirected: {to_email}] {subject}" if self.redirect_to else subject

        msg = EmailMessage()
        msg["Subject"] = target_subject
        msg["From"] = self.sender
        msg["To"] = target_email
        msg.set_content(text_body or "Bu e-postayı görüntülemek için HTML destekli bir istemci kullanın.")
        msg.add_alternative(html_body, subtype="html")

        with smtplib.SMTP(self.host, self.port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(self.username, self.password)
            server.send_message(msg)

        result = {"status": "sent", "to": target_email, "subject": target_subject}
        if self.redirect_to:
            result["original_to"] = to_email
        return result


def send_email(
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str | None = None,
) -> dict[str, str]:
    """Convenience helper to dispatch an email using MailService."""
    return MailService().send_email(
        to_email=to_email,
        subject=subject,
        html_body=html_body,
        text_body=text_body,
    )


def send_welcome_email(to_email: str, full_name: str, role: str) -> dict[str, str]:
    """Send a welcome email to a newly registered user via Mailtrap."""
    subject = "Alumni Tracking System'e Hoş Geldiniz"
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 560px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px;">
        <h2 style="color: #0f172a; margin-top: 0;">Hoş Geldiniz, {full_name}!</h2>
        <p style="color: #334155; line-height: 1.6;">
            <strong>İstanbul Üniversitesi — Alumni Tracking System</strong> hesabınız
            <strong>{role}</strong> rolü ile başarıyla oluşturuldu.
        </p>
        <p style="color: #334155; line-height: 1.6;">
            Duyuruları takip edebilir, iş ilanlarına başvurabilir ve profilinizi güncelleyebilirsiniz.
        </p>
        <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 20px 0;" />
        <p style="color: #64748b; font-size: 12px; margin-bottom: 0;">
            Bu e-posta Mailtrap SMTP servis katmanı (services/mail_service.py) üzerinden otomatik gönderilmiştir.
        </p>
    </div>
    """
    text_body = (
        f"Hoş Geldiniz, {full_name}!\n\n"
        f"Alumni Tracking System hesabınız '{role}' rolü ile oluşturuldu."
    )
    return send_email(to_email=to_email, subject=subject, html_body=html_body, text_body=text_body)


def send_welcome_email_safe(to_email: str, full_name: str, role: str) -> None:
    """Best-effort welcome email sender for background tasks (never breaks registration)."""
    try:
        send_welcome_email(to_email=to_email, full_name=full_name, role=role)
    except Exception as exc:
        logger.warning("Welcome email could not be sent to %s: %s", to_email, exc)


def send_password_reset_email(to_email: str, full_name: str, reset_url: str) -> dict[str, str]:
    """Send a password reset link email via Mailtrap."""
    subject = "Alumni Tracking System — Şifre Sıfırlama Talebi"
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 560px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px;">
        <h2 style="color: #004d34; margin-top: 0;">Şifre Sıfırlama Talebi</h2>
        <p style="color: #334155; line-height: 1.6;">
            Merhaba <strong>{full_name}</strong>, hesabınız için bir şifre sıfırlama talebi aldık.
        </p>
        <p style="margin: 22px 0;">
            <a href="{reset_url}" style="display: inline-block; padding: 12px 22px; background: #006847; color: #ffffff; text-decoration: none; border-radius: 8px; font-weight: 700;">
                Şifremi Sıfırla →
            </a>
        </p>
        <p style="color: #475569; font-size: 13px; line-height: 1.5;">
            Bağlantı 30 dakika boyunca geçerlidir. Eğer bu talebi siz oluşturmadıysanız bu e-postayı dikkate almayabilirsiniz.
        </p>
        <p style="color: #64748b; font-size: 12px; word-break: break-all;">
            Alternatif bağlantı: {reset_url}
        </p>
    </div>
    """
    text_body = (
        f"Merhaba {full_name},\n\n"
        f"Şifrenizi sıfırlamak için aşağıdaki bağlantıyı kullanın (30 dakika geçerlidir):\n{reset_url}"
    )
    return send_email(to_email=to_email, subject=subject, html_body=html_body, text_body=text_body)


def send_password_reset_email_safe(to_email: str, full_name: str, reset_url: str) -> None:
    """Best-effort password reset email sender for background tasks."""
    try:
        send_password_reset_email(to_email=to_email, full_name=full_name, reset_url=reset_url)
    except Exception as exc:
        logger.warning("Password reset email could not be sent to %s: %s", to_email, exc)
