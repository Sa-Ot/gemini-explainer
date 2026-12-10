import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
OUTPUTS_DIR = DATA_DIR / "outputs"


class Status:
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"
    FINISHED = (DONE, FAILED)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)

    uploads: Mapped[List["Upload"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:
        return f"User(id={self.id}, email={self.email!r})"


class Upload(Base):
    __tablename__ = "uploads"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    uid: Mapped[uuid.UUID] = mapped_column(Uuid, unique=True, nullable=False, default=uuid.uuid4)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    upload_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
    finish_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=Status.PENDING)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)

    user: Mapped[Optional[User]] = relationship(back_populates="uploads")

    @property
    def extension(self) -> str:
        return Path(self.filename).suffix

    @property
    def upload_path(self) -> Path:
        """Where the uploaded file is saved: the uploads folder, named only by the UID."""
        return UPLOADS_DIR / f"{self.uid}{self.extension}"

    @property
    def output_path(self) -> Path:
        """Where the explanation JSON is saved: the outputs folder, named only by the UID."""
        return OUTPUTS_DIR / f"{self.uid}.json"

    @property
    def is_finished(self) -> bool:
        return self.status in Status.FINISHED

    def mark_processing(self) -> None:
        self.status = Status.PROCESSING

    def mark_done(self) -> None:
        self.status = Status.DONE
        self.finish_time = datetime.now()

    def mark_failed(self, error: str) -> None:
        self.status = Status.FAILED
        self.error_message = error
        self.finish_time = datetime.now()

    def __repr__(self) -> str:
        return f"Upload(id={self.id}, uid={self.uid}, filename={self.filename!r}, status={self.status!r})"
