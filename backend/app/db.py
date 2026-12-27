import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True, pool_size=8, max_overflow=12)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def database():
    with Session() as db:
        yield db
