"""Metrics collection for performance monitoring."""

import time
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

from agentic_codegen.db.database import get_db


class MetricsCollector:
    """Collects and records performance metrics."""

    def __init__(self) -> None:
        """Initialize metrics collector."""
        self.metrics: Dict[str, List[float]] = {}
        self.counters: Dict[str, int] = {}
        self.db: Optional[Any] = None

    def set_database(self, db: Any) -> None:
        """Set database for persisting metrics.

        Args:
            db: Database instance
        """
        self.db = db

    def record_metric(
        self,
        metric_name: str,
        value: float,
        run_id: Optional[str] = None,
    ) -> None:
        """Record a metric value.

        Args:
            metric_name: Name of metric
            value: Metric value
            run_id: Run ID for database persistence
        """
        if metric_name not in self.metrics:
            self.metrics[metric_name] = []
        self.metrics[metric_name].append(value)

        # Persist to database if available
        if self.db and run_id:
            try:
                self.db.record_metric(
                    run_id=run_id,
                    metric_name=metric_name,
                    metric_value=value,
                )
            except Exception:
                pass  # Fail silently to not interrupt operations

    def increment_counter(self, counter_name: str, amount: int = 1) -> None:
        """Increment a counter.

        Args:
            counter_name: Name of counter
            amount: Amount to increment
        """
        if counter_name not in self.counters:
            self.counters[counter_name] = 0
        self.counters[counter_name] += amount

    def get_metric_stats(self, metric_name: str) -> Optional[Dict[str, float]]:
        """Get statistics for a metric.

        Args:
            metric_name: Name of metric

        Returns:
            Dict with min, max, avg, count
        """
        if metric_name not in self.metrics:
            return None

        values = self.metrics[metric_name]
        if not values:
            return None

        return {
            "min": min(values),
            "max": max(values),
            "avg": sum(values) / len(values),
            "count": len(values),
            "sum": sum(values),
        }

    def get_counter(self, counter_name: str) -> int:
        """Get counter value.

        Args:
            counter_name: Name of counter

        Returns:
            Counter value
        """
        return self.counters.get(counter_name, 0)

    @contextmanager
    def timer(self, metric_name: str, run_id: Optional[str] = None) -> Iterator[None]:
        """Context manager for timing operations.

        Args:
            metric_name: Name for the timing metric
            run_id: Run ID for database persistence

        Yields:
            Nothing (context manager)
        """
        start_time = time.time()
        try:
            yield
        finally:
            elapsed_ms = (time.time() - start_time) * 1000
            self.record_metric(metric_name, elapsed_ms, run_id=run_id)

    def get_all_stats(self) -> Dict[str, Any]:
        """Get statistics for all metrics.

        Returns:
            Dict with all metric stats
        """
        return {
            "metrics": {name: self.get_metric_stats(name) for name in self.metrics.keys()},
            "counters": self.counters.copy(),
        }

    def clear(self) -> None:
        """Clear all metrics and counters."""
        self.metrics.clear()
        self.counters.clear()

    def export_json(self) -> Dict[str, Any]:
        """Export metrics as JSON-serializable dict.

        Returns:
            JSON-serializable metrics dict
        """
        return {
            "metrics": {
                name: {
                    "values": values,
                    "stats": self.get_metric_stats(name),
                }
                for name, values in self.metrics.items()
            },
            "counters": self.counters.copy(),
        }


# Global metrics collector instance
_metrics_collector: Optional[MetricsCollector] = None


def get_metrics_collector() -> MetricsCollector:
    """Get or create global metrics collector.

    Returns:
        Metrics collector instance
    """
    global _metrics_collector
    if _metrics_collector is None:
        _metrics_collector = MetricsCollector()
        try:
            _metrics_collector.set_database(get_db())
        except Exception:
            pass  # Database might not be initialized yet
    return _metrics_collector


def record_metric(
    metric_name: str,
    value: float,
    run_id: Optional[str] = None,
) -> None:
    """Record a metric using global collector.

    Args:
        metric_name: Name of metric
        value: Metric value
        run_id: Run ID for database persistence
    """
    get_metrics_collector().record_metric(metric_name, value, run_id=run_id)


def get_metric_stats(metric_name: str) -> Optional[Dict[str, float]]:
    """Get metric statistics using global collector.

    Args:
        metric_name: Name of metric

    Returns:
        Statistics dict or None
    """
    return get_metrics_collector().get_metric_stats(metric_name)


@contextmanager
def time_operation(metric_name: str, run_id: Optional[str] = None) -> Iterator[None]:
    """Time an operation using global collector.

    Args:
        metric_name: Name for the timing metric
        run_id: Run ID for database persistence

    Yields:
        Nothing (context manager)
    """
    with get_metrics_collector().timer(metric_name, run_id=run_id):
        yield
