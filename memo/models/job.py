from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import ForeignKey, Identity, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from memo.models.base import Base

# waiting은 사람의 승인을 기다린다는 뜻이다.
JobStatus = Literal["queued", "running", "done", "failed", "waiting"]


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (Index("jobs_status_id_idx", "status", "id"),)

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    thread_id: Mapped[UUID] = mapped_column(
        ForeignKey("threads.id", ondelete="CASCADE")
    )
    text: Mapped[str]
    status: Mapped[JobStatus] = mapped_column(String, server_default="queued")
    attempts: Mapped[int] = mapped_column(server_default="0")
    output: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
