"""
reDB metrics collection.

Provides metrics for monitoring SDK behavior:
    - Request counts and latencies
    - Error rates
    - Connection pool stats
    - Emission throughput

This is a placeholder implementation. In production, this
would integrate with Prometheus or OpenTelemetry Metrics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Counter:
    """
    A monotonically increasing counter.

    Use for counting events like requests, errors, etc.

    Example:
        >>> requests = Counter("redb_requests_total", "Total requests")
        >>> requests.inc()
        >>> requests.inc(labels={"method": "fetch_context"})
    """

    name: str
    description: str
    _values: dict[tuple[tuple[str, str], ...], float] = field(default_factory=dict)

    def inc(self, value: float = 1.0, labels: dict[str, str] | None = None) -> None:
        """
        Increment the counter.

        Args:
            value: Amount to increment (default: 1)
            labels: Optional labels for this observation
        """
        key = tuple(sorted((labels or {}).items()))
        self._values[key] = self._values.get(key, 0) + value

    def get(self, labels: dict[str, str] | None = None) -> float:
        """Get the current counter value."""
        key = tuple(sorted((labels or {}).items()))
        return self._values.get(key, 0)


@dataclass
class Gauge:
    """
    A metric that can go up and down.

    Use for values like current connections, queue size, etc.

    Example:
        >>> connections = Gauge("redb_connections", "Active connections")
        >>> connections.set(5)
        >>> connections.inc()
        >>> connections.dec()
    """

    name: str
    description: str
    _values: dict[tuple[tuple[str, str], ...], float] = field(default_factory=dict)

    def set(self, value: float, labels: dict[str, str] | None = None) -> None:
        """Set the gauge value."""
        key = tuple(sorted((labels or {}).items()))
        self._values[key] = value

    def inc(self, value: float = 1.0, labels: dict[str, str] | None = None) -> None:
        """Increment the gauge."""
        key = tuple(sorted((labels or {}).items()))
        self._values[key] = self._values.get(key, 0) + value

    def dec(self, value: float = 1.0, labels: dict[str, str] | None = None) -> None:
        """Decrement the gauge."""
        key = tuple(sorted((labels or {}).items()))
        self._values[key] = self._values.get(key, 0) - value

    def get(self, labels: dict[str, str] | None = None) -> float:
        """Get the current gauge value."""
        key = tuple(sorted((labels or {}).items()))
        return self._values.get(key, 0)


@dataclass
class Histogram:
    """
    A metric for tracking distributions.

    Use for latencies, request sizes, etc.

    Example:
        >>> latency = Histogram("redb_request_latency_ms", "Request latency")
        >>> latency.observe(45.2)
        >>> latency.observe(123.5, labels={"method": "fetch_context"})
    """

    name: str
    description: str
    buckets: list[float] = field(default_factory=lambda: [10, 50, 100, 250, 500, 1000, 5000])
    _observations: dict[tuple[tuple[str, str], ...], list[float]] = field(default_factory=dict)

    def observe(self, value: float, labels: dict[str, str] | None = None) -> None:
        """
        Record an observation.

        Args:
            value: The observed value
            labels: Optional labels for this observation
        """
        key = tuple(sorted((labels or {}).items()))
        if key not in self._observations:
            self._observations[key] = []
        self._observations[key].append(value)

    def get_summary(self, labels: dict[str, str] | None = None) -> dict[str, Any]:
        """
        Get summary statistics.

        Returns:
            Dictionary with count, sum, min, max, avg
        """
        key = tuple(sorted((labels or {}).items()))
        observations = self._observations.get(key, [])
        if not observations:
            return {"count": 0, "sum": 0, "min": 0, "max": 0, "avg": 0}
        return {
            "count": len(observations),
            "sum": sum(observations),
            "min": min(observations),
            "max": max(observations),
            "avg": sum(observations) / len(observations),
        }


class MetricsRegistry:
    """
    Registry for metrics.

    Manages all metrics and provides access to them.

    Example:
        >>> registry = MetricsRegistry()
        >>> requests = registry.counter("redb_requests_total", "Total requests")
        >>> latency = registry.histogram("redb_latency_ms", "Latency")
    """

    def __init__(self) -> None:
        """Initialize the registry."""
        self._counters: dict[str, Counter] = {}
        self._gauges: dict[str, Gauge] = {}
        self._histograms: dict[str, Histogram] = {}

    def counter(self, name: str, description: str = "") -> Counter:
        """Get or create a counter."""
        if name not in self._counters:
            self._counters[name] = Counter(name, description)
        return self._counters[name]

    def gauge(self, name: str, description: str = "") -> Gauge:
        """Get or create a gauge."""
        if name not in self._gauges:
            self._gauges[name] = Gauge(name, description)
        return self._gauges[name]

    def histogram(
        self,
        name: str,
        description: str = "",
        buckets: list[float] | None = None,
    ) -> Histogram:
        """Get or create a histogram."""
        if name not in self._histograms:
            hist = Histogram(name, description)
            if buckets:
                hist.buckets = buckets
            self._histograms[name] = hist
        return self._histograms[name]

    def export(self) -> dict[str, Any]:
        """
        Export all metrics.

        Returns:
            Dictionary of all metric values
        """
        result: dict[str, Any] = {
            "counters": {},
            "gauges": {},
            "histograms": {},
        }
        for name, counter in self._counters.items():
            result["counters"][name] = dict(counter._values)
        for name, gauge in self._gauges.items():
            result["gauges"][name] = dict(gauge._values)
        for name, histogram in self._histograms.items():
            result["histograms"][name] = {
                str(k): histogram.get_summary(dict(k) if k else None)
                for k in histogram._observations
            }
        return result


# Default registry instance
default_registry = MetricsRegistry()

