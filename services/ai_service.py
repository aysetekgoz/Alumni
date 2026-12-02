"""Outbound AI service (Out Services integration via Google Gemini API)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional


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


class AIService:
    """Service layer wrapper for multi-purpose AI tasks powered by Google Gemini."""

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    def __init__(self) -> None:
        fallback = _load_env_fallback()
        self.api_key = (os.getenv("GEMINI_API_KEY") or fallback.get("GEMINI_API_KEY", "")).strip()
        self.model = (
            os.getenv("GEMINI_MODEL") or fallback.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        ).strip()

    def generate(self, prompt: str, system_instruction: Optional[str] = None) -> str:
        """Send a prompt to Google Gemini API and return the generated text."""
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY ortam değişkeni tanımlı olmalıdır.")

        url = f"{self.BASE_URL}/{self.model}:generateContent"
        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Gemini API hatası ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Gemini API bağlantı hatası: {exc.reason}") from exc

        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini API boş yanıt döndürdü.")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts).strip()
        if not text:
            raise RuntimeError("Gemini API metin içeriği üretmedi.")
        return text

    def generate_cover_letter(self, user: Dict[str, Any], job: Dict[str, Any]) -> str:
        """Generate a personalized Turkish cover letter for a job application."""
        full_name = f"{user.get('first_name', '')} {user.get('last_name', '')}".strip() or "Aday"
        department = user.get("department") or "Yönetim Bilişim Sistemleri"
        grad_year = user.get("graduation_year") or "Mezun/Öğrenci"
        role = user.get("role") or "alumni"

        prompt = (
            f"Aşağıdaki bilgilere göre Türkçe, profesyonel, samimi ve kısa (maksimum 180 kelime) "
            f"bir iş başvurusu ön yazısı (cover letter) yaz. Sadece ön yazı metnini döndür.\n\n"
            f"Aday: {full_name} ({role}, Bölüm: {department}, Mezuniyet Yılı: {grad_year})\n"
            f"İlan Başlığı: {job.get('title', '')}\n"
            f"Şirket: {job.get('company', '')}\n"
            f"Şehir: {job.get('city', 'Belirtilmemiş')}\n"
            f"İlan Açıklaması: {job.get('description', 'Genel başvuru')}"
        )
        return self.generate(
            prompt,
            system_instruction="Sen İstanbul Üniversitesi YBS Mezun Takip Sistemi kariyer danışmanısın.",
        )

    def generate_job_description(
        self,
        title: str,
        company: str,
        city: str = "",
        employment_type: str = "",
    ) -> str:
        """Generate a structured job posting description."""
        prompt = (
            f"Aşağıdaki pozisyon için Türkçe, net ve profesyonel bir iş ilanı açıklaması yaz "
            f"(Görev Tanımı ve Aranan Nitelikler maddeleriyle, maksimum 160 kelime). "
            f"Markdown başlık kullanma, sade düz metin ve madde işaretleri kullan.\n\n"
            f"Pozisyon: {title}\n"
            f"Şirket: {company}\n"
            f"Şehir: {city or 'Belirtilmemiş'}\n"
            f"Çalışma Şekli: {employment_type or 'Tam Zamanlı'}"
        )
        return self.generate(
            prompt,
            system_instruction="Sen İK ve kariyer ilanı hazırlama uzmanısın.",
        )

    def generate_announcement(self, topic: str, audience: str = "Mezunlar ve Öğrenciler") -> str:
        """Generate a formal university announcement draft."""
        prompt = (
            f"İstanbul Üniversitesi Yönetim Bilişim Sistemleri Mezun Takip Sistemi için "
            f"aşağıdaki konuda kurumsal, net ve davetkar bir Türkçe duyuru metni yaz "
            f"(maksimum 140 kelime).\n\n"
            f"Konu: {topic}\n"
            f"Hedef Kitle: {audience}"
        )
        return self.generate(
            prompt,
            system_instruction="Sen üniversite mezun ilişkileri koordinatörüsün.",
        )

    def ask_assistant(
        self,
        question: str,
        user: Optional[Dict[str, Any]] = None,
        context_summary: str = "",
    ) -> str:
        """Answer user questions using live Alumni system context (jobs & announcements)."""
        user_info = ""
        if user:
            user_info = (
                f"Kullanıcı: {user.get('first_name', '')} {user.get('last_name', '')} "
                f"(Rol: {user.get('role', '')}, Bölüm: {user.get('department', '')})\n"
            )
        prompt = (
            f"{user_info}"
            f"Sistemdeki Güncel Veriler:\n{context_summary}\n\n"
            f"Kullanıcının Sorusu: {question}\n\n"
            f"Yukarıdaki sistem verilerini ve kariyer bilgini kullanarak kısa, net ve yardımcı "
            f"bir Türkçe yanıt ver."
        )
        return self.generate(
            prompt,
            system_instruction=(
                "Sen İstanbul Üniversitesi YBS Alumni Tracking System yapay zeka asistanısın. "
                "Kısa, doğru ve uygulanabilir yanıtlar verirsin."
            ),
        )
