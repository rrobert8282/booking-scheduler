from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.core.exceptions import NotFoundError

engine = create_engine(settings.database_url, pool_pre_ping=True, pool_recycle=300)
SessionLocal = sessionmaker(autoflush=False, bind=engine)


def get_db():
    with SessionLocal() as db:
        yield db


def get_or_404(db: Session, model, record_id: int):
    record = db.get(model, record_id)
    if record is None:
        raise NotFoundError(f"{model.__name__} not found")
    return record


def save(db: Session, record):
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
