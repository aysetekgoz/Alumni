
"""
İlk admin kullanıcısını oluşturma aracı (CLI veya başlangıç ortam değişkenleriyle).

Kullanım (CLI):
    python -m database.create_admin --email admin@istanbul.edu.tr --password GucluSifre123

Kullanım (Ortam değişkenleriyle - ör. Render start.sh içinde otomatik):
    ADMIN_EMAIL=admin@istanbul.edu.tr ADMIN_PASSWORD=GucluSifre123 python -m database.create_admin
"""
import argparse
import os
import sys

from models.user import User


def ensure_admin(
    email: str,
    password: str,
    first_name: str = "Sistem",
    last_name: str = "Yöneticisi",
    department: str = "Yönetim Bilişim Sistemleri",
    update_password: bool = False,
) -> dict:
    clean_email = email.strip().lower()
    if not clean_email or not password or len(password) < 6:
        raise ValueError("Geçerli bir ADMIN_EMAIL ve en az 6 karakterli ADMIN_PASSWORD gereklidir.")

    existing = User.get_by_email(clean_email)
    if existing:
        updated = User.patch(existing["id"], {"role": "admin", "is_active": True}) or existing
        if update_password or not User.get_password_hash(existing["id"]):
            User.update_password(existing["id"], password)
        print(f"[create_admin] Mevcut kullanıcı admin olarak doğrulandı: {clean_email} (id={updated['id']})")
        return updated

    created = User.create(
        {
            "first_name": first_name.strip() or "Sistem",
            "last_name": last_name.strip() or "Yöneticisi",
            "email": clean_email,
            "password": password,
            "role": "admin",
            "is_active": True,
            "graduation_year": None,
            "department": department.strip() or "Yönetim Bilişim Sistemleri",
        }
    )
    print(f"[create_admin] İlk admin kullanıcısı oluşturuldu: {clean_email} (id={created['id']})")
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description="İlk admin hesabını oluştur veya yetkilendir.")
    parser.add_argument("--email", default=os.getenv("ADMIN_EMAIL", ""))
    parser.add_argument("--password", default=os.getenv("ADMIN_PASSWORD", ""))
    parser.add_argument("--name", default="", help="Tam ad soyad (örn. 'Ayşe Saliha Tekgöz')")
    parser.add_argument("--first-name", default=os.getenv("ADMIN_FIRST_NAME", "Sistem"))
    parser.add_argument("--last-name", default=os.getenv("ADMIN_LAST_NAME", "Yöneticisi"))
    parser.add_argument(
        "--department",
        default=os.getenv("ADMIN_DEPARTMENT", "Yönetim Bilişim Sistemleri"),
    )
    parser.add_argument(
        "--update-password",
        action="store_true",
        help="Kullanıcı zaten varsa şifresini de günceller.",
    )
    args = parser.parse_args()

    if not args.email or not args.password:
        print(
            "Hata: --email ve --password (veya ADMIN_EMAIL / ADMIN_PASSWORD ortam değişkenleri) zorunludur.",
            file=sys.stderr,
        )
        return 1

    first_name = args.first_name
    last_name = args.last_name
    if args.name.strip():
        parts = args.name.strip().rsplit(" ", 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else "Yöneticisi"

    ensure_admin(
        email=args.email,
        password=args.password,
        first_name=first_name,
        last_name=last_name,
        department=args.department,
        update_password=args.update_password,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
