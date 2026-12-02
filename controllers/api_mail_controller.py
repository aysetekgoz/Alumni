from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from services import send_email

router = APIRouter(prefix="/api/mail", tags=["ApiMail"])


class TestMailRequest(BaseModel):
    to_email: str = Field(..., min_length=3, description="Alıcı e-posta adresi")
    subject: str = Field(
        default="Alumni Tracking System - Mailtrap Test",
        min_length=1,
        max_length=150,
    )
    message: str = Field(
        default="Bu e-posta Alumni Tracking System Mailtrap entegrasyonu üzerinden gönderilmiştir.",
        min_length=1,
    )


@router.post(
    "/test",
    summary="Mailtrap Test E-postası Gönder",
    status_code=status.HTTP_200_OK,
)
def send_test_mail(payload: TestMailRequest):
    """Service layer (MailService) üzerinden Mailtrap SMTP ile test e-postası gönderir."""
    html_body = f"""
    <div style="font-family: Arial, sans-serif; max-width: 560px; margin: 0 auto; padding: 20px; border: 1px solid #e2e8f0; border-radius: 10px;">
        <h3 style="color: #0f172a; margin-top: 0;">{payload.subject}</h3>
        <p style="color: #334155; line-height: 1.6;">{payload.message}</p>
        <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 16px 0;" />
        <p style="color: #64748b; font-size: 12px; margin-bottom: 0;">
            Alumni Tracking System · Service Layer → Out Services (Mailtrap.io)
        </p>
    </div>
    """
    try:
        return send_email(
            to_email=payload.to_email.strip(),
            subject=payload.subject.strip(),
            html_body=html_body,
            text_body=payload.message,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"E-posta gönderilemedi: {exc}",
        ) from exc
