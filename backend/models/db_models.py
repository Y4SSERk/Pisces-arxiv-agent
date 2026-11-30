import uuid
from typing import List, Optional
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship, Mapped, mapped_column
from database import Base
class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    query: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    runs: Mapped[List["Run"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")
class Run(Base):
    __tablename__ = "runs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversations.id"), nullable=False)
    
    paper_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cluster_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    conflict_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    status: Mapped[str] = mapped_column(String, default="running")
    final_review: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    
    eval_coverage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eval_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eval_coherence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eval_conflict_qual: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eval_citation_qual: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eval_overall: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    conversation: Mapped["Conversation"] = relationship(back_populates="runs")
