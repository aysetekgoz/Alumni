import os
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def normalize_database_url(url: str) -> str:
    """Neon / Render postgres:// veya postgresql:// adreslerini SQLAlchemy psycopg2 formatına çevirir."""
    cleaned = url.strip()
    if cleaned.upper().startswith("DATABASE_URL="):
        cleaned = cleaned[len("DATABASE_URL=") :].strip()
    if cleaned.lower().startswith("psql "):
        cleaned = cleaned[5:].strip()
    cleaned = cleaned.strip("'").strip('"').strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg2://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg2://" + cleaned[len("postgresql://") :]
    return cleaned


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL ortam değişkeni tanımlı değil")
    return normalize_database_url(url)


@lru_cache(maxsize=1)
def get_engine():
    # pool_pre_ping ve pool_recycle=300: Neon serverless 5 dk uyku modundan sonra kopuk bağlantıları yeniler
    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
        pool_recycle=300,
    )


@lru_cache(maxsize=1)
def get_session_factory():
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


@contextmanager
def session_scope():
    """Bir işlem (transaction) açar; hata olursa geri alır, yoksa commit eder."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
