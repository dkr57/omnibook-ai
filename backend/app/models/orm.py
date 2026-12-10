"""SQLAlchemy ORM models for jobs, chapters, and event logs."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class BookJob(Base):
    """Persisted book generation job + JSON blobs for pipeline artifacts."""

    __tablename__ = "book_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    state: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    config_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    outline_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    chapters_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    illustrations_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    character_anchor_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    onboarding_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    events: Mapped[list["JobEvent"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="JobEvent.created_at",
    )
    chapters: Mapped[list["ChapterRecord"]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="ChapterRecord.chapter_index",
    )


class ChapterRecord(Base):
    """Normalized chapter rows (status + content) for pipeline assertions."""

    __tablename__ = "chapters"
    __table_args__ = (
        UniqueConstraint("job_id", "chapter_index", name="uq_chapters_job_index"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("book_jobs.id", ondelete="CASCADE"), index=True
    )
    chapter_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="DRAFT", nullable=False, index=True
    )
    content_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    job: Mapped["BookJob"] = relationship(back_populates="chapters")


class JobEvent(Base):
    """Append-only event log with timestamps for pipeline-order assertions."""

    __tablename__ = "job_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("book_jobs.id", ondelete="CASCADE"), index=True
    )
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    job: Mapped["BookJob"] = relationship(back_populates="events")
