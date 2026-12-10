"""Shared data layer: the SQLite database, the ORM models and the shared data folders.

Importing this package connects to the database (always the same file inside the `db` folder,
no matter from where the code is run) and creates the tables if they do not exist yet.
"""
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from .models import Base, Status, Upload, User

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(__file__).resolve().parent / "explainer.db"

engine = create_engine(f"sqlite:///{DB_PATH}")


@event.listens_for(engine, "connect")
def enable_foreign_keys(connection, _record) -> None:
    """SQLite ignores foreign keys (and ON DELETE CASCADE) unless this is turned on."""
    connection.execute("PRAGMA foreign_keys = ON")

Session = sessionmaker(engine, expire_on_commit=False)


def init_db(reset: bool = False) -> None:
    """Create all the tables. With reset=True, drop them first (a clean database)."""
    if reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


init_db()

__all__ = ["Base", "DB_PATH", "PROJECT_ROOT", "Session", "Status", "Upload", "User", "engine", "init_db"]
