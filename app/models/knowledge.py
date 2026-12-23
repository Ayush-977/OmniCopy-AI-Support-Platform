from datetime import datetime
from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, utc_now


class Article(Base):
    __tablename__ = "knowledge_articles"
    __table_args__ = (UniqueConstraint("owner", "fingerprint", name="uq_article_body"),)
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    fingerprint: Mapped[str] = mapped_column(String(64))
    passages: Mapped[list] = mapped_column(JSON)
    vectors: Mapped[list | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
