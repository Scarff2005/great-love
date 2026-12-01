import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# The test suite points this at a temporary file so that running the tests
# never touches the database sitting next to the source.
DATABASE_URL = os.environ.get(
    "GREAT_LOVE_DATABASE_URL",
    "sqlite:///./great_love.db",
)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()
