"""Database connection and operations."""

import os
from datetime import datetime, timedelta
from typing import Any, List, Optional
from uuid import uuid4

from sqlalchemy import create_engine, func
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from agentic_codegen.db.models import AgentStep, Base, PerformanceMetric, Run


class Database:
    """Synchronous database interface."""

    def __init__(self, database_url: Optional[str] = None):
        """Initialize database connection.

        Args:
            database_url: PostgreSQL connection string. Defaults to env var.
        """
        self.database_url: str = (
            database_url
            if database_url is not None
            else os.getenv("DATABASE_URL", "postgresql://localhost/agentic_codegen")
        )
        engine_kwargs: dict[str, Any] = {
            "echo": False,
        }
        # Connection pool options only apply to non-SQLite databases
        if not self.database_url.startswith("sqlite"):
            engine_kwargs.update(
                {
                    "pool_pre_ping": True,
                    "pool_size": 10,
                    "max_overflow": 20,
                }
            )
        self.engine = create_engine(self.database_url, **engine_kwargs)
        self.SessionLocal = sessionmaker(bind=self.engine, class_=Session, expire_on_commit=False)

    def init_db(self) -> None:
        """Initialize database tables."""
        Base.metadata.create_all(bind=self.engine)

    def get_session(self) -> Session:
        """Get a database session."""
        return self.SessionLocal()

    def close(self) -> None:
        """Close database connections."""
        self.engine.dispose()

    # ========================================================================
    # Run Operations
    # ========================================================================

    def create_run(
        self,
        input_code: str,
        target_language: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> str:
        """Create a new run record.

        Args:
            input_code: The input Python code
            target_language: Target language (cpp, rust, go)
            metadata: Additional metadata

        Returns:
            Run ID
        """
        session = self.get_session()
        run_id = str(uuid4())
        run = Run(
            id=run_id,
            input_code=input_code,
            target_language=target_language,
            status="pending",
            metadata=metadata or {},
        )
        session.add(run)
        session.commit()
        session.close()
        return run_id

    def get_run(self, run_id: str) -> Optional[Run]:
        """Get a run by ID."""
        session = self.get_session()
        run = session.query(Run).filter(Run.id == run_id).first()
        session.close()
        return run

    def update_run_status(
        self,
        run_id: str,
        status: str,
        success: bool = False,
        output_code: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> None:
        """Update run status.

        Args:
            run_id: Run ID
            status: New status
            success: Whether run succeeded
            output_code: Generated code
            error_message: Error message if failed
        """
        session = self.get_session()
        run = session.query(Run).filter(Run.id == run_id).first()
        if run:
            run.status = status
            run.success = success
            if output_code:
                run.output_code = output_code
            if error_message:
                run.error_message = error_message
            if status == "running" and not run.started_at:
                run.started_at = datetime.utcnow()
            elif status == "completed":
                run.completed_at = datetime.utcnow()
                if run.started_at:
                    run.duration_ms = (run.completed_at - run.started_at).total_seconds() * 1000
            session.commit()
        session.close()

    def get_runs(
        self,
        limit: int = 100,
        offset: int = 0,
        status: Optional[str] = None,
        language: Optional[str] = None,
    ) -> List[Run]:
        """Get runs with optional filters.

        Args:
            limit: Max results
            offset: Pagination offset
            status: Filter by status
            language: Filter by target language

        Returns:
            List of runs
        """
        session = self.get_session()
        query = session.query(Run).order_by(Run.created_at.desc())
        if status:
            query = query.filter(Run.status == status)
        if language:
            query = query.filter(Run.target_language == language)
        runs = query.offset(offset).limit(limit).all()
        session.close()
        return runs

    # ========================================================================
    # Agent Step Operations
    # ========================================================================

    def create_agent_step(
        self,
        run_id: str,
        agent_name: str,
        step_type: str,
        step_number: int,
        input_code: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> int:
        """Create an agent step record.

        Args:
            run_id: Parent run ID
            agent_name: Name of the agent
            step_type: Type of step
            step_number: Step number in sequence
            input_code: Input code for this step
            details: Additional details

        Returns:
            Agent step ID
        """
        session = self.get_session()
        step = AgentStep(
            run_id=run_id,
            agent_name=agent_name,
            step_type=step_type,
            step_number=step_number,
            input_code=input_code,
            status="pending",
            details=details or {},
        )
        session.add(step)
        session.commit()
        step_id = step.id
        session.close()
        return step_id

    def update_agent_step(
        self,
        step_id: int,
        status: str,
        success: bool = False,
        output_code: Optional[str] = None,
        duration_ms: float = 0,
        tokens_used: Optional[int] = None,
        error_message: Optional[str] = None,
    ) -> None:
        """Update agent step status.

        Args:
            step_id: Step ID
            status: New status
            success: Whether step succeeded
            output_code: Output code
            duration_ms: Execution time
            tokens_used: Tokens consumed
            error_message: Error message
        """
        session = self.get_session()
        step = session.query(AgentStep).filter(AgentStep.id == step_id).first()
        if step:
            step.status = status
            step.success = success
            if output_code:
                step.output_code = output_code
            step.duration_ms = duration_ms
            if tokens_used:
                step.tokens_used = tokens_used
            if error_message:
                step.error_message = error_message
            if status == "running" and not step.started_at:
                step.started_at = datetime.utcnow()
            elif status == "completed":
                step.completed_at = datetime.utcnow()
            session.commit()
        session.close()

    def get_agent_steps(self, run_id: str) -> List[AgentStep]:
        """Get all agent steps for a run."""
        session = self.get_session()
        steps = (
            session.query(AgentStep)
            .filter(AgentStep.run_id == run_id)
            .order_by(AgentStep.step_number)
            .all()
        )
        session.close()
        return steps

    # ========================================================================
    # Performance Metric Operations
    # ========================================================================

    def record_metric(
        self,
        run_id: str,
        metric_name: str,
        metric_value: float,
        unit: str = "ms",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        """Record a performance metric.

        Args:
            run_id: Parent run ID
            metric_name: Name of metric
            metric_value: Value of metric
            unit: Unit of measurement
            details: Additional details
        """
        session = self.get_session()
        metric = PerformanceMetric(
            run_id=run_id,
            metric_name=metric_name,
            metric_value=metric_value,
            unit=unit,
            details=details or {},
        )
        session.add(metric)
        session.commit()
        session.close()

    def get_metrics(self, run_id: str) -> List[PerformanceMetric]:
        """Get all metrics for a run."""
        session = self.get_session()
        metrics = (
            session.query(PerformanceMetric)
            .filter(PerformanceMetric.run_id == run_id)
            .order_by(PerformanceMetric.created_at)
            .all()
        )
        session.close()
        return metrics

    # ========================================================================
    # Analytics Operations
    # ========================================================================

    def get_success_rate(self, days: int = 7) -> float:
        """Get success rate for last N days.

        Args:
            days: Number of days to analyze

        Returns:
            Success rate (0.0 - 1.0)
        """
        session = self.get_session()
        cutoff = datetime.utcnow() - timedelta(days=days)
        total = session.query(func.count(Run.id)).filter(Run.created_at >= cutoff).scalar()
        successful = (
            session.query(func.count(Run.id)).filter(Run.created_at >= cutoff, Run.success).scalar()
        )
        session.close()
        return successful / total if total > 0 else 0.0

    def get_average_duration(self, days: int = 7) -> float:
        """Get average run duration for last N days (in ms).

        Args:
            days: Number of days to analyze

        Returns:
            Average duration in milliseconds
        """
        session = self.get_session()
        cutoff = datetime.utcnow() - timedelta(days=days)
        avg = (
            session.query(func.avg(Run.duration_ms))
            .filter(Run.created_at >= cutoff, Run.duration_ms.isnot(None))
            .scalar()
        )
        session.close()
        return avg or 0.0

    def cleanup_old_runs(self, days: int = 90) -> int:
        """Delete runs older than N days.

        Args:
            days: Age threshold

        Returns:
            Number of runs deleted
        """
        session = self.get_session()
        cutoff = datetime.utcnow() - timedelta(days=days)
        count = session.query(Run).filter(Run.created_at < cutoff).delete(synchronize_session=False)
        session.commit()
        session.close()
        return count


class AsyncDatabase:
    """Asynchronous database interface (for Task 2.2)."""

    def __init__(self, database_url: Optional[str] = None):
        """Initialize async database.

        Args:
            database_url: Async PostgreSQL URL (postgresql+asyncpg://)
        """
        self.database_url: str = (
            database_url
            if database_url is not None
            else os.getenv(
                "ASYNC_DATABASE_URL",
                "postgresql+asyncpg://localhost/agentic_codegen",
            )
        )
        self.engine = create_async_engine(
            self.database_url,
            echo=False,
            pool_pre_ping=True,
        )
        self.AsyncSessionLocal: Any = sessionmaker(  # type: ignore[call-overload]
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def init_db(self) -> None:
        """Initialize async database tables."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def get_session(self) -> AsyncSession:
        """Get an async database session."""
        return self.AsyncSessionLocal()  # type: ignore[no-any-return]

    async def close(self) -> None:
        """Close async database connections."""
        await self.engine.dispose()


# ============================================================================
# Dependency Injection
# ============================================================================

_db_instance: Optional[Database] = None


def init_db(database_url: Optional[str] = None) -> Database:
    """Initialize and return database instance.

    Args:
        database_url: PostgreSQL connection string

    Returns:
        Database instance
    """
    global _db_instance
    _db_instance = Database(database_url)
    _db_instance.init_db()
    return _db_instance


def get_db() -> Database:
    """Get the database instance.

    Returns:
        Database instance
    """
    global _db_instance
    if _db_instance is None:
        _db_instance = init_db()
    return _db_instance
