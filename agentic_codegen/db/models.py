"""SQLAlchemy models for database persistence."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class Run(Base):
    """Represents a single code generation run."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    input_code: Mapped[str] = mapped_column(Text)
    output_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_language: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32))  # pending, running, completed, failed
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cost_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    run_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)

    # Relationships
    agent_steps: Mapped[list["AgentStep"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    performance_metrics: Mapped[list["PerformanceMetric"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<Run(id={self.id}, language={self.target_language}, "
            f"status={self.status}, success={self.success})>"
        )


class AgentStep(Base):
    """Represents a single agent step within a run."""

    __tablename__ = "agent_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("runs.id"))
    agent_name: Mapped[str] = mapped_column(String(128))
    step_type: Mapped[str] = mapped_column(String(64))  # analyze, translate, optimize, verify
    step_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32))  # pending, running, completed, failed
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    input_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0)
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    run: Mapped["Run"] = relationship(back_populates="agent_steps")

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<AgentStep(id={self.id}, run_id={self.run_id}, "
            f"agent={self.agent_name}, status={self.status})>"
        )


class PerformanceMetric(Base):
    """Tracks performance metrics for each run."""

    __tablename__ = "performance_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("runs.id"))
    metric_name: Mapped[str] = mapped_column(String(128))
    metric_value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(32))  # ms, tokens, bytes, etc.
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)

    # Relationships
    run: Mapped["Run"] = relationship(back_populates="performance_metrics")

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<PerformanceMetric(id={self.id}, metric={self.metric_name}, "
            f"value={self.metric_value}{self.unit})>"
        )


# Index definitions for performance
# These would be added in migrations
"""
from sqlalchemy import Index

# Performance indices
Index("ix_runs_created_at", Run.created_at)
Index("ix_runs_status", Run.status)
Index("ix_runs_target_language", Run.target_language)
Index("ix_agent_steps_run_id", AgentStep.run_id)
Index("ix_agent_steps_status", AgentStep.status)
Index("ix_performance_metrics_run_id", PerformanceMetric.run_id)
Index("ix_performance_metrics_metric_name", PerformanceMetric.metric_name)
"""
