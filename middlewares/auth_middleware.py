import hashlib
import hmac
import logging
import os
from typing import Callable, Optional

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware

from models.user import User

logger = logging.getLogger(__name__)
_DEV_FALLBACK_SECRET = "iu-ybs-alumni-dev-secret"


def is_production() -> bool:
    return os.getenv("APP_ENV", "").strip().lower() == "production"


def get_app_secret() -> str:
    secret = os.getenv("SECRET_KEY", "").strip()
    if secret:
        return secret
    if is_production():
        logger.warning("SECRET_KEY ortam değişkeni tanımlı değil! Üretimde mutlaka güçlü bir SECRET_KEY ayarlayın.")
    return _DEV_FALLBACK_SECRET


def is_secure_request(request: Request) -> bool:
    if is_production() or request.url.scheme == "https":
        return True
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    return forwarded_proto.split(",")[0].strip().lower() == "https"


def sign_session_user_id(user_id: int) -> str:
    payload = str(user_id)
    sig = hmac.new(
        f"session:{get_app_secret()}".encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}.{sig}"


def verify_session_user_id(cookie_val: Optional[str]) -> Optional[int]:
    if not cookie_val:
        return None
    if "." in cookie_val:
        user_id_str, sig = cookie_val.split(".", 1)
        if not user_id_str.isdigit():
            return None
        expected = hmac.new(
            f"session:{get_app_secret()}".encode("utf-8"),
            user_id_str.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if hmac.compare_digest(sig, expected):
            return int(user_id_str)
        return None
    # Yerel geliştirmede mevcut imzasız çerezleri kırmamak için yalnızca prod dışında kabul et
    if not is_production() and cookie_val.isdigit():
        return int(cookie_val)
    return None


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Auth Middleware:
    Her istekte 'alumni_user_id' oturum çerezini kontrol eder ve geçerli
    kullanıcıyı `request.state.current_user` üzerine ekler.
    Oturum açmamış istekleri:
    - Web / tarayıcı rotalarında '/login' sayfasına yönlendirir (302),
    - '/api/...' rotalarında 401 Unauthorized JSON yanıtı döner.
    """

    PUBLIC_PATHS = {
        "/",
        "/register",
        "/login",
        "/logout",
        "/forgot-password",
        "/reset-password",
        "/404",
        "/health",
        "/api/health",
        "/api/swagger",
        "/docs",
        "/openapi.json",
        "/redoc",
    }
    PUBLIC_PREFIXES = ("/static/",)

    @classmethod
    def _is_public(cls, path: str) -> bool:
        if path in cls.PUBLIC_PATHS:
            return True
        return any(path.startswith(prefix) for prefix in cls.PUBLIC_PREFIXES)

    @staticmethod
    def _resolve_user(request: Request) -> Optional[dict]:
        user_id = verify_session_user_id(request.cookies.get("alumni_user_id"))
        if user_id is None:
            return None
        user = User.get_by_id(user_id)
        if not user or not user.get("is_active", True):
            return None
        return user

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        current_user = self._resolve_user(request)
        request.state.current_user = current_user

        if self._is_public(path) or current_user is not None:
            return await call_next(request)

        accept = request.headers.get("accept", "")
        wants_json = path.startswith("/api") and "text/html" not in accept
        if wants_json:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "status_code": status.HTTP_401_UNAUTHORIZED,
                    "error": "Unauthorized",
                    "detail": "Bu işlem için giriş yapmanız gerekiyor.",
                    "path": path,
                },
            )

        response = RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
        if request.cookies.get("alumni_user_id"):
            response.delete_cookie(key="alumni_user_id")
        return response
