from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings
from .models import Base


def _connect_args(db_url: str) -> dict:
    if db_url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {}


def build_engine(db_url: str | None = None):
    settings = get_settings()
    target_db_url = db_url or settings.db_url
    return create_engine(target_db_url, future=True, connect_args=_connect_args(target_db_url))


def build_session_factory(db_url: str | None = None):
    engine = build_engine(db_url)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(db_url: str | None = None) -> None:
    engine = build_engine(db_url)
    Base.metadata.create_all(engine)


@contextmanager
def session_scope(db_url: str | None = None):
    session_factory = build_session_factory(db_url)
    session: Session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
