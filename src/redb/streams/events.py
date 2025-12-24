"""
reDB event types.

Events are the triggers that drive agent work. The mesh delivers
events to agents via subscriptions, with full metadata about
the event source, timing, and context.

This is NOT a raw message — events include governance metadata
and integrate with the context system.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class EventSource:
    """
    Source information for an event.

    Tracks where the event originated.
    """

    product: str  # Source data product
    partition: str | None = None  # Partition key
    offset: str | None = None  # Offset in the stream
    timestamp: datetime | None = None  # When event was produced


@dataclass
class EventBundle:
    """
    An event delivered to an agent.

    EventBundle wraps the event payload with metadata:
        - Source information (where it came from)
        - Timing (when it was produced, delivered)
        - Correlation (tracing IDs)
        - Context hints (what context to expand)

    Agents receive EventBundles via subscriptions and process
    them to perform work.

    Attributes:
        event_id: Unique identifier for this event
        event_type: Type of event (e.g., "order.created")
        payload: The event data
        source: Source information
        produced_at: When the event was produced
        delivered_at: When the event was delivered to this agent
        correlation_id: Correlation ID for tracing
        context_hints: Hints about what context to expand
        metadata: Additional event metadata

    Example:
        >>> for task in client.agent(pool="fraud.reviewers", purpose="fraud_review"):
        ...     event = task.event
        ...     print(f"Processing {event.event_type}: {event.event_id}")
        ...     ctx = task.context(view="fraud_signals_v2")
        ...     # Process...
    """

    event_id: str
    event_type: str
    payload: dict[str, Any]
    source: EventSource
    produced_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    delivered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: str | None = None
    context_hints: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __getitem__(self, key: str) -> Any:
        """Access payload values directly."""
        return self.payload[key]

    def get(self, key: str, default: Any = None) -> Any:
        """Get a payload value with default."""
        return self.payload.get(key, default)

    @property
    def age_ms(self) -> int:
        """Age of the event in milliseconds since production."""
        delta = datetime.now(timezone.utc) - self.produced_at
        return int(delta.total_seconds() * 1000)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "payload": self.payload,
            "source": {
                "product": self.source.product,
                "partition": self.source.partition,
                "offset": self.source.offset,
                "timestamp": self.source.timestamp.isoformat() if self.source.timestamp else None,
            },
            "produced_at": self.produced_at.isoformat(),
            "delivered_at": self.delivered_at.isoformat(),
            "correlation_id": self.correlation_id,
            "context_hints": self.context_hints,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EventBundle:
        """Create an EventBundle from a dictionary."""
        source_data = data.get("source", {})
        source = EventSource(
            product=source_data.get("product", ""),
            partition=source_data.get("partition"),
            offset=source_data.get("offset"),
            timestamp=datetime.fromisoformat(source_data["timestamp"])
            if source_data.get("timestamp")
            else None,
        )
        return cls(
            event_id=data["event_id"],
            event_type=data["event_type"],
            payload=data.get("payload", {}),
            source=source,
            produced_at=datetime.fromisoformat(data["produced_at"])
            if "produced_at" in data
            else datetime.now(timezone.utc),
            delivered_at=datetime.now(timezone.utc),
            correlation_id=data.get("correlation_id"),
            context_hints=data.get("context_hints", {}),
            metadata=data.get("metadata", {}),
        )

