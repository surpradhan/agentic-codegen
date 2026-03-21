"""Initial database schema migration.

This migration creates the initial set of tables for the Agentic Code Generator:
- runs: Tracks each code generation run
- agent_steps: Tracks individual agent steps within a run
- performance_metrics: Tracks performance metrics

Migration ID: 001
Created: 2026-03-19
"""

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import Session

from agentic_codegen.db.models import Base


def upgrade(database_url: str) -> None:
    """Apply the migration.

    Args:
        database_url: PostgreSQL connection string
    """
    engine = create_engine(database_url)
    Base.metadata.create_all(bind=engine)

    # Create indices for performance
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE INDEX IF NOT EXISTS ix_runs_created_at ON runs(created_at DESC);
            CREATE INDEX IF NOT EXISTS ix_runs_status ON runs(status);
            CREATE INDEX IF NOT EXISTS ix_runs_target_language ON runs(target_language);
            CREATE INDEX IF NOT EXISTS ix_runs_success ON runs(success);
            CREATE INDEX IF NOT EXISTS ix_agent_steps_run_id ON agent_steps(run_id);
            CREATE INDEX IF NOT EXISTS ix_agent_steps_status ON agent_steps(status);
            CREATE INDEX IF NOT EXISTS ix_agent_steps_agent_name ON agent_steps(agent_name);
            CREATE INDEX IF NOT EXISTS ix_performance_metrics_run_id ON performance_metrics(run_id);
            CREATE INDEX IF NOT EXISTS ix_performance_metrics_metric_name ON performance_metrics(metric_name);
            """
        )

    engine.dispose()


def downgrade(database_url: str) -> None:
    """Revert the migration.

    Args:
        database_url: PostgreSQL connection string
    """
    engine = create_engine(database_url)

    with engine.begin() as conn:
        # Drop indices
        conn.exec_driver_sql(
            """
            DROP INDEX IF EXISTS ix_performance_metrics_metric_name;
            DROP INDEX IF EXISTS ix_performance_metrics_run_id;
            DROP INDEX IF EXISTS ix_agent_steps_agent_name;
            DROP INDEX IF EXISTS ix_agent_steps_status;
            DROP INDEX IF EXISTS ix_agent_steps_run_id;
            DROP INDEX IF EXISTS ix_runs_success;
            DROP INDEX IF EXISTS ix_runs_target_language;
            DROP INDEX IF EXISTS ix_runs_status;
            DROP INDEX IF EXISTS ix_runs_created_at;
            """
        )

        # Drop tables in reverse order (due to foreign keys)
        Base.metadata.drop_all(bind=conn)

    engine.dispose()
