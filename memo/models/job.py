from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Identity, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from memo.models.base import Base


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (Index("jobs_status_id_idx", "status", "id"),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    thread_id: Mapped[UUID] = mapped_column(
        ForeignKey("threads.id", ondelete="CASCADE")
    )
    text: Mapped[str]
    """queued, running, done, failed, waiting"""
    status: Mapped[str] = mapped_column(server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default="0")
    output: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
