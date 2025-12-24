"""
reDB telemetry module.

Provides observability for the SDK:
    - Distributed tracing
    - Metrics collection
    - Logging integration

Telemetry helps operators understand SDK behavior,
diagnose issues, and monitor performance.

This module is optional — the SDK works without it,
but enabling telemetry provides valuable insights.
"""

from redb.telemetry.metrics import Counter, Gauge, Histogram, MetricsRegistry
from redb.telemetry.tracing import Span, Tracer

__all__ = [
    "Counter",
    "Gauge",
    "Histogram",
    "MetricsRegistry",
    "Span",
    "Tracer",
]

