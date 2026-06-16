from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker
from contextlib import contextmanager

from app.core.setup.config import settings

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_session():
    """Context manager for database sessions, ideal for background tasks."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
