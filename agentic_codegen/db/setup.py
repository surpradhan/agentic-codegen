"""Database setup and initialization utilities."""

import os
from typing import Optional

from sqlalchemy import text

from agentic_codegen.db.database import Database, init_db


def setup_database(database_url: Optional[str] = None) -> Database:
    """Initialize database with all tables and indices.

    Args:
        database_url: PostgreSQL connection URL. Uses env var if not provided.

    Returns:
        Initialized Database instance
    """
    db = init_db(database_url)
    db.init_db()
    _create_indices(db)
    return db


def _create_indices(db: Database) -> None:
    """Create performance indices on tables.

    Args:
        db: Database instance
    """
    session = db.get_session()
    try:
        # Create indices for runs table
        session.execute(
            text("CREATE INDEX IF NOT EXISTS ix_runs_created_at ON runs(created_at DESC)")
        )
        session.execute(text("CREATE INDEX IF NOT EXISTS ix_runs_status ON runs(status)"))
        session.execute(
            text("CREATE INDEX IF NOT EXISTS ix_runs_target_language ON runs(target_language)")
        )
        session.execute(text("CREATE INDEX IF NOT EXISTS ix_runs_success ON runs(success)"))

        # Create indices for agent_steps table
        session.execute(
            text("CREATE INDEX IF NOT EXISTS ix_agent_steps_run_id ON agent_steps(run_id)")
        )
        session.execute(
            text("CREATE INDEX IF NOT EXISTS ix_agent_steps_status ON agent_steps(status)")
        )
        session.execute(
            text("CREATE INDEX IF NOT EXISTS ix_agent_steps_agent_name ON agent_steps(agent_name)")
        )

        # Create indices for performance_metrics table
        session.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_performance_metrics_run_id"
                " ON performance_metrics(run_id)"
            )
        )
        session.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_performance_metrics_metric_name"
                " ON performance_metrics(metric_name)"
            )
        )

        session.commit()
    except Exception as e:
        session.rollback()
        print(f"Warning: Could not create indices: {e}")
    finally:
        session.close()


def verify_database(database_url: Optional[str] = None) -> bool:
    """Verify database is properly set up.

    Args:
        database_url: PostgreSQL connection URL

    Returns:
        True if database is properly configured
    """
    try:
        db = Database(database_url)
        session = db.get_session()

        # Test connection
        session.execute(text("SELECT 1"))

        # Test tables exist
        result = session.execute(
            text(
                """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            """
            )
        )
        tables = {row[0] for row in result.fetchall()}

        required_tables = {"runs", "agent_steps", "performance_metrics"}
        if not required_tables.issubset(tables):
            print(f"Missing tables: {required_tables - tables}")
            return False

        session.close()
        return True

    except Exception as e:
        print(f"Database verification failed: {e}")
        return False


def reset_database(database_url: Optional[str] = None, confirm: bool = False) -> bool:
    """Reset (drop and recreate) entire database.

    WARNING: This will delete all data!

    Args:
        database_url: PostgreSQL connection URL
        confirm: Must be True to actually reset

    Returns:
        True if reset succeeded
    """
    if not confirm:
        print("Reset aborted: confirm=True required")
        return False

    try:
        db = Database(database_url)
        session = db.get_session()

        # Drop all tables
        from agentic_codegen.db.models import Base

        Base.metadata.drop_all(bind=db.engine)

        session.commit()
        session.close()

        # Recreate tables
        setup_database(database_url)
        print("Database reset successfully")
        return True

    except Exception as e:
        print(f"Database reset failed: {e}")
        return False


# CLI entry point
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Database setup utility")
    parser.add_argument(
        "command",
        choices=["init", "verify", "reset"],
        help="Command to execute",
    )
    parser.add_argument(
        "--database-url",
        help="Database URL (uses env var if not provided)",
    )

    args = parser.parse_args()

    database_url = args.database_url or os.getenv(
        "DATABASE_URL", "postgresql://localhost/agentic_codegen"
    )

    if args.command == "init":
        print(f"Initializing database: {database_url}")
        db = setup_database(database_url)
        print("✅ Database initialized successfully")

    elif args.command == "verify":
        print(f"Verifying database: {database_url}")
        if verify_database(database_url):
            print("✅ Database is properly configured")
        else:
            print("❌ Database verification failed")

    elif args.command == "reset":
        confirmation = input("⚠️  This will DELETE all data. Type 'yes' to confirm: ")
        if confirmation.lower() == "yes":
            reset_database(database_url, confirm=True)
        else:
            print("Reset cancelled")
