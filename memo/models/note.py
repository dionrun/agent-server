from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from memo.models.base import Base


class Note(Base):
    __tablename__ = "notes"
    __table_args__ = (
        CheckConstraint("content <> ''", name="notes_content_not_empty"),
        UniqueConstraint("user_id", "source_key", name="notes_user_id_source_key_key"),
        Index("notes_user_id_created_at_idx", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    content: Mapped[str]
    source_key: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
