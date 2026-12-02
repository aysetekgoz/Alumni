from typing import Optional
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from models.announcement import Announcement
from models.job_posting import JobPosting
from services import AIService

router = APIRouter(prefix="/api/ai", tags=["ApiAI"])


class CoverLetterRequest(BaseModel):
    job_id: Optional[int] = None
    title: Optional[str] = None
    company: Optional[str] = None
    city: Optional[str] = None
    description: Optional[str] = None


class JobDescriptionRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    company: str = Field(..., min_length=2, max_length=150)
    city: str = ""
    employment_type: str = ""


class AnnouncementDraftRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=200)
    audience: str = "Mezunlar ve Öğrenciler"


class AssistantAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


@router.post("/cover-letter", summary="AI ile Ön Yazı (Cover Letter) Oluştur")
def ai_cover_letter(payload: CoverLetterRequest, request: Request):
    current_user = getattr(request.state, "current_user", None) or {}
    job_data = {
        "title": payload.title or "",
        "company": payload.company or "",
        "city": payload.city or "",
        "description": payload.description or "",
    }
    if payload.job_id is not None:
        found = JobPosting.get_by_id(payload.job_id)
        if not found:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="İş ilanı bulunamadı.")
        job_data = found

    if not job_data.get("title"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ön yazı üretmek için job_id veya ilan başlığı gereklidir.",
        )

    try:
        text = AIService().generate_cover_letter(current_user, job_data)
        return {"text": text}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI servisi yanıt veremedi: {exc}",
        ) from exc


@router.post("/job-description", summary="AI ile İş İlanı Açıklaması Oluştur")
def ai_job_description(payload: JobDescriptionRequest):
    try:
        text = AIService().generate_job_description(
            title=payload.title.strip(),
            company=payload.company.strip(),
            city=payload.city.strip(),
            employment_type=payload.employment_type.strip(),
        )
        return {"text": text}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI servisi yanıt veremedi: {exc}",
        ) from exc


@router.post("/announcement", summary="AI ile Duyuru Metni Oluştur")
def ai_announcement_draft(payload: AnnouncementDraftRequest):
    try:
        text = AIService().generate_announcement(
            topic=payload.topic.strip(),
            audience=payload.audience.strip(),
        )
        return {"text": text}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI servisi yanıt veremedi: {exc}",
        ) from exc


@router.post("/ask", summary="İÜ YBS AI Asistanına Sor")
def ai_ask_assistant(payload: AssistantAskRequest, request: Request):
    current_user = getattr(request.state, "current_user", None)
    jobs = [j for j in JobPosting.get_all() if j.get("is_active", True)][:8]
    announcements = Announcement.get_all()[:5]

    job_lines = [
        f"- #{j['id']} {j['title']} @ {j['company']} ({j.get('city') or 'Şehir belirtilmemiş'})"
        for j in jobs
    ]
    ann_lines = [f"- {a['title']}: {str(a.get('content', ''))[:100]}" for a in announcements]
    context_summary = (
        "Aktif İş İlanları:\n"
        + ("\n".join(job_lines) if job_lines else "Henüz aktif ilan yok.")
        + "\n\nSon Duyurular:\n"
        + ("\n".join(ann_lines) if ann_lines else "Henüz duyuru yok.")
    )

    try:
        answer = AIService().ask_assistant(
            question=payload.question.strip(),
            user=current_user,
            context_summary=context_summary,
        )
        return {"answer": answer}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI servisi yanıt veremedi: {exc}",
        ) from exc
