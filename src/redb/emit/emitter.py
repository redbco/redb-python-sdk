"""
reDB emitter.

The Emitter sends facts and actions to the mesh. Agents use emissions
to publish decisions, observations, and derived data rather than
mutating databases directly.

Emissions support:
    - Idempotency keys for exactly-once delivery
    - Schema validation
    - Batching for efficiency
    - Correlation for tracing

This is NOT a database write. Emissions are routed through the mesh
with full governance and audit.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from redb.client import RedbClient


class EmissionStatus(Enum):
    """Status of an emission."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"  # Idempotency key already seen


@dataclass
class Emission:
    """
    A pending or completed emission.

    Represents an emission sent to the mesh with its status
    and any response metadata.

    Attributes:
        emission_id: Unique identifier for this emission
        product: Target data product
        event: The emitted event data
        idempotency_key: Key for exactly-once delivery
        status: Current status
        emitted_at: When the emission was sent
        response_metadata: Metadata from the mesh response
    """

    emission_id: str
    product: str
    event: dict[str, Any]
    idempotency_key: str | None = None
    status: EmissionStatus = EmissionStatus.PENDING
    emitted_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    response_metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_successful(self) -> bool:
        """Whether the emission was successful."""
        return self.status in (EmissionStatus.ACCEPTED, EmissionStatus.DUPLICATE)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "emission_id": self.emission_id,
            "product": self.product,
            "event": self.event,
            "idempotency_key": self.idempotency_key,
            "status": self.status.value,
            "emitted_at": self.emitted_at.isoformat(),
            "response_metadata": self.response_metadata,
        }


class Emitter:
    """
    Emits facts and actions to the mesh.

    The Emitter is the interface for agents to publish data back
    to the mesh. Instead of writing to databases directly, agents
    emit facts (observations) and actions (decisions) that the
    mesh routes to appropriate data products.

    Emissions support:
        - Idempotency: Use keys to ensure exactly-once delivery
        - Batching: Emit multiple events efficiently
        - Validation: Mesh validates against product schemas
        - Audit: Full provenance is maintained

    Example:
        >>> client.emit(
        ...     product="orders.actions",
        ...     event={
        ...         "order_id": "ORD-123",
        ...         "action": "FLAG_FOR_REVIEW",
        ...         "confidence": 0.93,
        ...         "reason": "High risk pattern detected"
        ...     },
        ...     idempotency_key="decision-abc123"
        ... )
    """

    def __init__(self, client: RedbClient) -> None:
        """
        Initialize the emitter.

        Args:
            client: The RedbClient to use for emissions
        """
        self._client = client
        self._pending: list[Emission] = []

    def emit(
        self,
        product: str,
        event: dict[str, Any],
        *,
        idempotency_key: str | None = None,
        metadata: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> Emission:
        """
        Emit an event to a data product.

        Sends an event to the specified data product. The mesh
        validates, routes, and persists the event.

        Args:
            product: Target data product (e.g., "orders.actions")
            event: The event payload
            idempotency_key: Key for exactly-once delivery
            metadata: Additional metadata
            correlation_id: Correlation ID for tracing

        Returns:
            Emission representing the result

        Raises:
            EmitError: If emission fails (validation, routing, etc.)
            TransportError: If communication fails

        Example:
            >>> emission = client.emit(
            ...     product="orders.actions",
            ...     event={"order_id": "ORD-123", "action": "APPROVE"},
            ...     idempotency_key="approval-xyz789"
            ... )
            >>> assert emission.is_successful
        """
        emission = Emission(
            emission_id=str(uuid.uuid4()),
            product=product,
            event=event,
            idempotency_key=idempotency_key,
        )

        # TODO: Implement actual emission via gRPC
        # For now, simulate success
        emission.status = EmissionStatus.ACCEPTED

        return emission

    def emit_batch(
        self,
        product: str,
        events: list[dict[str, Any]],
        *,
        idempotency_keys: list[str] | None = None,
    ) -> list[Emission]:
        """
        Emit multiple events in a batch.

        More efficient than individual emissions for high-volume
        scenarios. Each event can have its own idempotency key.

        Args:
            product: Target data product
            events: List of event payloads
            idempotency_keys: Optional keys for each event

        Returns:
            List of Emission results

        Example:
            >>> emissions = emitter.emit_batch(
            ...     product="orders.events",
            ...     events=[
            ...         {"order_id": "ORD-1", "status": "processed"},
            ...         {"order_id": "ORD-2", "status": "processed"},
            ...     ],
            ...     idempotency_keys=["proc-1", "proc-2"]
            ... )
        """
        keys: list[str | None] = list(idempotency_keys) if idempotency_keys else [None] * len(events)
        results = []

        for event, key in zip(events, keys):
            emission = self.emit(product=product, event=event, idempotency_key=key)
            results.append(emission)

        return results

    def stage(
        self,
        product: str,
        event: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> Emission:
        """
        Stage an event for later emission.

        Adds the event to a pending buffer that can be flushed
        later. Useful for batching emissions.

        Args:
            product: Target data product
            event: The event payload
            idempotency_key: Key for exactly-once delivery

        Returns:
            Pending Emission
        """
        emission = Emission(
            emission_id=str(uuid.uuid4()),
            product=product,
            event=event,
            idempotency_key=idempotency_key,
            status=EmissionStatus.PENDING,
        )
        self._pending.append(emission)
        return emission

    def flush(self) -> list[Emission]:
        """
        Flush all pending emissions.

        Sends all staged emissions in an efficient batch.

        Returns:
            List of emission results
        """
        if not self._pending:
            return []

        # TODO: Implement actual batch emission
        results = []
        for emission in self._pending:
            emission.status = EmissionStatus.ACCEPTED
            results.append(emission)

        self._pending = []
        return results

    @property
    def pending_count(self) -> int:
        """Number of pending emissions."""
        return len(self._pending)

