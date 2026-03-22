"""
Run history tracking and analytics for the Agentic Code Generator.
"""

import json
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .logger import get_logger

logger = get_logger(__name__)


@dataclass
class AgentStep:
    """Represents a single step in the agentic workflow."""

    agent_name: str
    step_type: str  # 'analysis', 'translation', 'optimization', 'verification', 'refinement'
    start_time: float
    end_time: Optional[float] = None
    success: bool = True
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    model_used: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

    @property
    def duration(self) -> float:
        """Calculate step duration."""
        if self.end_time is None:
            return 0.0
        return self.end_time - self.start_time

    def complete(self, success: bool = True, error: Optional[str] = None, **kwargs: Any) -> None:
        """Mark the step as completed."""
        self.end_time = time.time()
        self.success = success
        if error:
            self.error = error
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)


@dataclass
class ConversionRun:
    """Represents a complete conversion run."""

    run_id: str
    timestamp: float
    input_file: str
    output_file: str
    target_language: str
    success: bool
    total_duration: float
    agent_steps: List[AgentStep]
    metadata: Dict[str, Any]
    error_summary: Optional[str] = None

    @property
    def datetime(self) -> datetime:
        """Get datetime object for the run."""
        return datetime.fromtimestamp(self.timestamp)

    @property
    def agent_flow(self) -> List[Dict[str, Any]]:
        """Get the agentic flow as a list of steps."""
        return [asdict(step) for step in self.agent_steps]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data["datetime"] = self.datetime.isoformat()
        return data


class RunHistoryManager:
    """Manages conversion run history and analytics."""

    def __init__(self, history_file: str = "run_history.json", max_runs: int = 1000):
        """
        Initialize the run history manager.

        Args:
            history_file: Path to the history file
            max_runs: Maximum number of runs to keep
        """
        self.history_file = Path(history_file)
        self.max_runs = max_runs
        self.runs: List[ConversionRun] = []
        self.current_run: Optional[ConversionRun] = None
        self.current_step: Optional[AgentStep] = None

        self._load_history()
        logger.info(f"Run history manager initialized with {len(self.runs)} historical runs")

    def _load_history(self) -> None:
        """Load run history from file."""
        if self.history_file.exists():
            try:
                with open(self.history_file, "r") as f:
                    data = json.load(f)

                self.runs = []
                for run_data in data.get("runs", []):
                    # Convert dict back to ConversionRun
                    agent_steps = [AgentStep(**step) for step in run_data["agent_steps"]]
                    run = ConversionRun(
                        run_id=run_data["run_id"],
                        timestamp=run_data["timestamp"],
                        input_file=run_data["input_file"],
                        output_file=run_data["output_file"],
                        target_language=run_data["target_language"],
                        success=run_data["success"],
                        total_duration=run_data["total_duration"],
                        agent_steps=agent_steps,
                        metadata=run_data["metadata"],
                        error_summary=run_data.get("error_summary"),
                    )
                    self.runs.append(run)

                logger.info(f"Loaded {len(self.runs)} runs from history file")

            except Exception as e:
                logger.error(f"Failed to load run history: {e}")
                self.runs = []
        else:
            logger.info("No existing history file found, starting fresh")

    def _save_history(self) -> None:
        """Save run history to file."""
        try:
            # Keep only the most recent runs
            if len(self.runs) > self.max_runs:
                self.runs = self.runs[-self.max_runs :]  # noqa: E203

            data = {
                "runs": [run.to_dict() for run in self.runs],
                "last_updated": time.time(),
                "total_runs": len(self.runs),
            }

            # Ensure directory exists
            self.history_file.parent.mkdir(parents=True, exist_ok=True)

            with open(self.history_file, "w") as f:
                json.dump(data, f, indent=2)

        except Exception as e:
            logger.error(f"Failed to save run history: {e}")

    def start_run(self, input_file: str, target_language: str = "cpp") -> str:
        """
        Start a new conversion run.

        Args:
            input_file: Path to input file
            target_language: Target language

        Returns:
            Run ID for the new run
        """
        run_id = str(uuid.uuid4())
        self.current_run = ConversionRun(
            run_id=run_id,
            timestamp=time.time(),
            input_file=input_file,
            output_file="",  # Will be set later
            target_language=target_language,
            success=False,
            total_duration=0.0,
            agent_steps=[],
            metadata={},
        )

        logger.info(f"Started new conversion run {run_id} for {input_file}")
        return run_id

    def start_agent_step(self, agent_name: str, step_type: str, **kwargs: Any) -> AgentStep:
        """
        Start a new agent step in the current run.

        Args:
            agent_name: Name of the agent
            step_type: Type of step ('analysis', 'translation', etc.)
            **kwargs: Additional step metadata

        Returns:
            The created AgentStep
        """
        if not self.current_run:
            raise RuntimeError("No active run. Call start_run() first.")

        step = AgentStep(
            agent_name=agent_name, step_type=step_type, start_time=time.time(), **kwargs
        )

        self.current_step = step
        self.current_run.agent_steps.append(step)

        logger.debug(f"Started agent step: {agent_name} - {step_type}")
        return step

    def complete_agent_step(
        self, success: bool = True, error: Optional[str] = None, **kwargs: Any
    ) -> None:
        """
        Complete the current agent step.

        Args:
            success: Whether the step was successful
            error: Error message if failed
            **kwargs: Additional completion data
        """
        if self.current_step:
            self.current_step.complete(success=success, error=error, **kwargs)
            logger.debug(
                f"Completed agent step: {self.current_step.agent_name} "
                f"- {self.current_step.step_type} "
                f"({'success' if success else 'failed'})"
            )

    def complete_run(
        self,
        output_file: str,
        success: bool,
        error_summary: Optional[str] = None,
        **metadata: Any,
    ) -> None:
        """
        Complete the current conversion run.

        Args:
            output_file: Path to output file
            success: Whether the conversion was successful
            error_summary: Summary of errors if any
            **metadata: Additional run metadata
        """
        if not self.current_run:
            raise RuntimeError("No active run to complete.")

        self.current_run.output_file = output_file
        self.current_run.success = success
        self.current_run.total_duration = time.time() - self.current_run.timestamp
        self.current_run.error_summary = error_summary
        self.current_run.metadata.update(metadata)

        # Add to history
        self.runs.append(self.current_run)

        logger.info(
            f"Completed conversion run {self.current_run.run_id}: "
            f"{'success' if success else 'failed'} "
            f"({self.current_run.total_duration:.2f}s)"
        )

        # Save to disk
        self._save_history()

        # Reset current run
        self.current_run = None
        self.current_step = None

    def get_run_history(
        self, limit: int = 50, successful_only: bool = False
    ) -> List[ConversionRun]:
        """
        Get recent run history.

        Args:
            limit: Maximum number of runs to return
            successful_only: Only return successful runs

        Returns:
            List of recent conversion runs
        """
        runs = self.runs
        if successful_only:
            runs = [run for run in runs if run.success]

        return runs[-limit:]  # Most recent first

    def get_run_statistics(self, days: int = 7) -> Dict[str, Any]:
        """
        Get run statistics for the specified period.

        Args:
            days: Number of days to analyze

        Returns:
            Statistics dictionary
        """
        cutoff_time = time.time() - (days * 24 * 60 * 60)
        recent_runs = [run for run in self.runs if run.timestamp >= cutoff_time]

        if not recent_runs:
            return {
                "period_days": days,
                "total_runs": 0,
                "success_rate": 0.0,
                "avg_duration": 0.0,
                "most_used_language": None,
                "error_summary": {},
            }

        successful_runs = [run for run in recent_runs if run.success]
        success_rate = len(successful_runs) / len(recent_runs)

        # Average duration
        durations = [run.total_duration for run in successful_runs]
        avg_duration = sum(durations) / len(durations) if durations else 0.0

        # Most used target language
        languages: Dict[str, int] = {}
        for run in recent_runs:
            languages[run.target_language] = languages.get(run.target_language, 0) + 1
        most_used_language = (
            max(languages.keys(), key=lambda k: languages[k]) if languages else None
        )

        # Error summary
        errors: Dict[str, int] = {}
        for run in recent_runs:
            if run.error_summary:
                errors[run.error_summary] = errors.get(run.error_summary, 0) + 1

        return {
            "period_days": days,
            "total_runs": len(recent_runs),
            "success_rate": success_rate,
            "avg_duration": avg_duration,
            "most_used_language": most_used_language,
            "error_summary": errors,
            "language_breakdown": languages,
        }

    def get_run_by_id(self, run_id: str) -> Optional[ConversionRun]:
        """
        Get a specific run by ID.

        Args:
            run_id: Run ID to search for

        Returns:
            ConversionRun if found, None otherwise
        """
        for run in self.runs:
            if run.run_id == run_id:
                return run
        return None

    def delete_old_runs(self, days_to_keep: int = 30) -> None:
        """
        Delete runs older than the specified number of days.

        Args:
            days_to_keep: Number of days of history to keep
        """
        cutoff_time = time.time() - (days_to_keep * 24 * 60 * 60)
        original_count = len(self.runs)
        self.runs = [run for run in self.runs if run.timestamp >= cutoff_time]

        deleted_count = original_count - len(self.runs)
        if deleted_count > 0:
            logger.info(f"Deleted {deleted_count} old runs (keeping {days_to_keep} days)")
            self._save_history()

    def export_runs(self, output_file: str, format: str = "json") -> None:
        """
        Export run history to a file.

        Args:
            output_file: Output file path
            format: Export format ('json' or 'csv')
        """
        if format.lower() == "json":
            data = {"export_time": time.time(), "runs": [run.to_dict() for run in self.runs]}
            with open(output_file, "w") as f:
                json.dump(data, f, indent=2)

        elif format.lower() == "csv":
            import csv

            with open(output_file, "w", newline="") as f:
                writer = csv.writer(f)
                # Write header
                writer.writerow(
                    [
                        "run_id",
                        "timestamp",
                        "datetime",
                        "input_file",
                        "output_file",
                        "target_language",
                        "success",
                        "total_duration",
                        "error_summary",
                    ]
                )

                # Write data
                for run in self.runs:
                    writer.writerow(
                        [
                            run.run_id,
                            run.timestamp,
                            run.datetime.isoformat(),
                            run.input_file,
                            run.output_file,
                            run.target_language,
                            run.success,
                            run.total_duration,
                            run.error_summary or "",
                        ]
                    )

        logger.info(f"Exported {len(self.runs)} runs to {output_file} in {format} format")


# Global instance
run_history = RunHistoryManager()


def get_run_history_manager() -> RunHistoryManager:
    """Get the global run history manager instance."""
    return run_history
