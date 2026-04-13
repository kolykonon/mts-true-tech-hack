# pipelines/app/services/db/models.py
from __future__ import annotations

import uuid
from sqlalchemy import Boolean, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.services.db.base import Base

class MemoryFact(Base):
    __tablename__ = "memory_facts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[str] = mapped_column(String(128), index=True)

    text: Mapped[str] = mapped_column(Text)
    text_hash: Mapped[str] = mapped_column(String(64), index=True)

    source: Mapped[str] = mapped_column(String(32), default="auto")
    kind: Mapped[str] = mapped_column(String(32), default="fact")

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    # В БД колонка может называться metadata, но атрибут — meta (чтобы не конфликтовать)
    meta: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)

    created_at: Mapped[object] = mapped_column(server_default=func.now())
    updated_at: Mapped[object] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("user_id", "text_hash", name="uq_memory_user_text_hash"),
    )