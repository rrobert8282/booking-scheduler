import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models import Base


@pytest.fixture(scope="function")
def db_session():
    engine = create_engine(settings.database_url)
    Base.metadata.create_all(engine)  # no-op if tables already exist
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    yield session

    # Clean up anything the test created
    session.rollback()
    session.close()
