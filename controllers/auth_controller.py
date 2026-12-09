import base64
import hashlib
import hmac
import os
import time
from typing import Optional
from urllib.parse import parse_qs, quote
from fastapi import APIRouter, BackgroundTasks, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from middlewares.auth_middleware import (
    get_app_secret,
    is_secure_request,
    sign_session_user_id,
)
from models.user import User
from services import send_password_reset_email_safe, send_welcome_email_safe
from views import UserView

router = APIRouter(tags=["Auth"])

ALLOWED_REGISTER_ROLES = ("alumni", "student", "academic", "staff", "admin")
RESET_TOKEN_TTL_SECONDS = 1800  # 30 minutes


def _sign_reset_payload(user_id: int, expires_at: int, password_hash: str) -> str:
    secret = f"{get_app_secret()}:{password_hash}".encode("utf-8")
    payload = f"{user_id}:{expires_at}".encode("utf-8")
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def _create_reset_token(user_id: int) -> str:
    password_hash = User.get_password_hash(user_id) or ""
    expires_at = int(time.time()) + RESET_TOKEN_TTL_SECONDS
    sig = _sign_reset_payload(user_id, expires_at, password_hash)
    raw = f"{user_id}:{expires_at}:{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _verify_reset_token(token: str) -> Optional[int]:
    try:
        decoded = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        user_id_str, expires_str, sig = decoded.split(":", 2)
        user_id = int(user_id_str)
        expires_at = int(expires_str)
    except Exception:
        return None

    if expires_at < int(time.time()):
        return None

    password_hash = User.get_password_hash(user_id)
    if password_hash is None:
        return None

    expected_sig = _sign_reset_payload(user_id, expires_at, password_hash)
    if not hmac.compare_digest(sig, expected_sig):
        return None
    return user_id


@router.get(
    "/register",
    summary="Kayıt Sayfası (Register Form)",
    response_class=HTMLResponse,
)
def get_register_page(request: Request):
    """Kayıt formunu (GET /register) görüntüler."""
    return UserView.render_register(request)


@router.post(
    "/register",
    summary="Yeni Kullanıcı Kaydı (Register)",
    response_class=HTMLResponse,
)
async def submit_register(request: Request, background_tasks: BackgroundTasks):
    """
    Kayıt formundan (POST /register) gelen verileri doğrular ve kullanıcıyı oluşturur.

    TODO (Service Layer - Şimdilik Pasif):
    Hibrit E-posta + Servis Katmanında Onay Akışı (services/auth_service.py) henüz
    aktif değildir. İlerleyen aşamada aşağıdaki kurallar servis katmanına taşınacaktır:
      1. Kurumsal/öğrenci e-postası (@ogr.iu.edu.tr, @istanbul.edu.tr) -> is_active = True
      2. Kişisel e-posta (gmail.com vb.) -> is_active = False (admin onayı bekler)
      3. Şifre hashleme (password_hash) ve users.role ('student' / 'alumni') kaydı
    """
    raw_body = await request.body()
    parsed = parse_qs(raw_body.decode("utf-8"))

    first_name = parsed.get("first_name", [""])[0].strip()
    last_name = parsed.get("last_name", [""])[0].strip()
    email = parsed.get("email", [""])[0].strip().lower()
    role = parsed.get("role", ["alumni"])[0].strip()
    department = parsed.get("department", [""])[0].strip()
    grad_year_raw = parsed.get("graduation_year", [""])[0].strip()
    password = parsed.get("password", [""])[0]
    password_confirm = parsed.get("password_confirm", [""])[0]

    form_data = {
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "role": role,
        "department": department,
        "graduation_year": grad_year_raw,
    }

    if not all([first_name, last_name, email, department, password]):
        return UserView.render_register(
            request,
            error="Lütfen tüm zorunlu alanları doldurun.",
            form_data=form_data,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if role not in ALLOWED_REGISTER_ROLES:
        return UserView.render_register(
            request,
            error="Geçersiz kullanıcı tipi seçildi.",
            form_data=form_data,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if role in ("alumni", "student") and not grad_year_raw:
        return UserView.render_register(
            request,
            error="Öğrenci ve mezun rolleri için mezuniyet yılı zorunludur.",
            form_data=form_data,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if grad_year_raw:
        try:
            graduation_year = int(grad_year_raw)
        except ValueError:
            return UserView.render_register(
                request,
                error="Mezuniyet yılı geçerli bir sayı olmalıdır.",
                form_data=form_data,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if not (1900 <= graduation_year <= 2100):
            return UserView.render_register(
                request,
                error="Mezuniyet yılı 1900 ile 2100 arasında olmalıdır.",
                form_data=form_data,
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    else:
        graduation_year = None

    if len(password) < 6:
        return UserView.render_register(
            request,
            error="Şifre en az 6 karakter olmalıdır.",
            form_data=form_data,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if password != password_confirm:
        return UserView.render_register(
            request,
            error="Şifreler birbiriyle eşleşmiyor.",
            form_data=form_data,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if User.get_by_email(email):
        return UserView.render_register(
            request,
            error=f"'{email}' adresi ile zaten kayıtlı bir kullanıcı bulunuyor.",
            form_data=form_data,
            status_code=status.HTTP_409_CONFLICT,
        )

    created = User.create(
        {
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "password": password,
            "role": role,
            "graduation_year": graduation_year,
            "department": department,
        }
    )

    background_tasks.add_task(
        send_welcome_email_safe,
        email,
        f"{first_name} {last_name}",
        role,
    )

    response = RedirectResponse(url="/home", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key="alumni_user_id",
        value=sign_session_user_id(created["id"]),
        httponly=True,
        samesite="lax",
        secure=is_secure_request(request),
    )
    return response


@router.get(
    "/login",
    summary="Giriş Sayfası (Login Form)",
    response_class=HTMLResponse,
)
def get_login_page(request: Request):
    """Giriş formunu (GET /login) görüntüler."""
    msg = request.query_params.get("msg")
    return UserView.render_login(request, message=msg)


@router.post(
    "/login",
    summary="Kullanıcı Girişi (Login)",
    response_class=HTMLResponse,
)
async def submit_login(request: Request):
    """
    Giriş formundan (POST /login) gelen e-posta ve şifreyi doğrular,
    oturum çerezini (cookie) ayarlayarak kullanıcıyı sisteme (/home) yönlendirir.

    TODO (Service Layer - Şimdilik Pasif):
    Üniversite üyelik doğrulaması (öğrenci/akademisyen/mezun domain kontrolü)
    ve is_active onay akışı servis katmanı (services/auth_service.py)
    eklendiğinde aktif edilecektir. Şu an yalnızca e-posta + şifre eşleşmesi yapılır.
    """
    raw_body = await request.body()
    parsed = parse_qs(raw_body.decode("utf-8"))

    email = parsed.get("email", [""])[0].strip().lower()
    password = parsed.get("password", [""])[0]
    form_data = {"email": email}

    if not email or not password:
        return UserView.render_login(
            request,
            error="Lütfen e-posta ve şifre alanlarını doldurun.",
            form_data=form_data,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = User.authenticate(email, password)
    if not user:
        return UserView.render_login(
            request,
            error="E-posta adresi veya şifre hatalı.",
            form_data=form_data,
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    response = RedirectResponse(url="/home", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key="alumni_user_id",
        value=sign_session_user_id(user["id"]),
        httponly=True,
        samesite="lax",
        secure=is_secure_request(request),
    )
    return response


@router.get(
    "/logout",
    summary="Sistemden Çıkış (Logout)",
)
@router.post(
    "/logout",
    summary="Sistemden Çıkış (Logout POST)",
)
def logout():
    """Oturum çerezini temizler ve kullanıcıyı giriş sayfasına (/login) yönlendirir."""
    response = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(key="alumni_user_id")
    return response


@router.get(
    "/forgot-password",
    summary="Şifremi Unuttum Sayfası",
    response_class=HTMLResponse,
)
def get_forgot_password_page(request: Request):
    """Şifre sıfırlama talep formunu (GET /forgot-password) görüntüler."""
    return UserView.render_forgot_password(request)


@router.post(
    "/forgot-password",
    summary="Şifre Sıfırlama Talebi",
    response_class=HTMLResponse,
)
async def submit_forgot_password(request: Request, background_tasks: BackgroundTasks):
    """E-posta adresine imzalı şifre sıfırlama bağlantısı gönderir."""
    raw_body = await request.body()
    parsed = parse_qs(raw_body.decode("utf-8"))
    email = parsed.get("email", [""])[0].strip().lower()

    if not email:
        return UserView.render_forgot_password(
            request,
            error="Lütfen e-posta adresinizi girin.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = User.get_by_email(email)
    if user:
        token = _create_reset_token(user["id"])
        configured_base = os.getenv("APP_BASE_URL", "").strip().rstrip("/")
        base_url = configured_base or str(request.base_url).rstrip("/")
        reset_url = f"{base_url}/reset-password?token={quote(token)}"
        full_name = f"{user['first_name']} {user['last_name']}".strip()
        background_tasks.add_task(send_password_reset_email_safe, email, full_name, reset_url)

    return UserView.render_forgot_password(
        request,
        message="Eğer bu e-posta adresi sistemde kayıtlıysa şifre sıfırlama bağlantısı gönderildi.",
        form_data={"email": email},
    )


@router.get(
    "/reset-password",
    summary="Yeni Şifre Belirleme Sayfası",
    response_class=HTMLResponse,
)
def get_reset_password_page(request: Request):
    """Şifre sıfırlama token'ını doğrular ve yeni şifre formunu gösterir."""
    token = request.query_params.get("token", "").strip()
    if not token or _verify_reset_token(token) is None:
        return UserView.render_reset_password(
            request,
            token="",
            error="Şifre sıfırlama bağlantısı geçersiz veya süresi dolmuş.",
            token_invalid=True,
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return UserView.render_reset_password(request, token=token)


@router.post(
    "/reset-password",
    summary="Yeni Şifreyi Kaydet",
    response_class=HTMLResponse,
)
async def submit_reset_password(request: Request):
    """Token'ı doğrular ve kullanıcının şifresini günceller."""
    raw_body = await request.body()
    parsed = parse_qs(raw_body.decode("utf-8"))

    token = parsed.get("token", [""])[0].strip()
    password = parsed.get("password", [""])[0]
    password_confirm = parsed.get("password_confirm", [""])[0]

    user_id = _verify_reset_token(token)
    if user_id is None:
        return UserView.render_reset_password(
            request,
            token="",
            error="Şifre sıfırlama bağlantısı geçersiz veya süresi dolmuş.",
            token_invalid=True,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if len(password) < 6:
        return UserView.render_reset_password(
            request,
            token=token,
            error="Yeni şifre en az 6 karakter olmalıdır.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if password != password_confirm:
        return UserView.render_reset_password(
            request,
            token=token,
            error="Şifreler birbiriyle eşleşmiyor.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    User.update_password(user_id, password)
    return RedirectResponse(
        url=f"/login?msg={quote('Şifreniz başarıyla güncellendi. Yeni şifrenizle giriş yapabilirsiniz.')}",
        status_code=status.HTTP_303_SEE_OTHER,
    )
