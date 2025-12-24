"""
reDB context request.

ContextRequest declares intent to fetch context from the mesh.
It specifies what context is needed, for what purpose, and with
what constraints.

This is NOT a query. You do not specify joins, filters, or projections.
You request a purpose-bound context view by name and keys.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class ContextRequest:
    """
    A request for context from the reDB mesh.

    ContextRequest is an immutable declaration of intent. It specifies:
        - The view: which logical context shape to fetch
        - The keys: which specific instance of that context
        - The purpose: why the context is being requested

    The mesh uses this information to:
        - Locate and assemble the context from underlying sources
        - Apply governance policies based on purpose
        - Mask or filter fields according to policy
        - Include appropriate provenance and lineage

    This is NOT a query builder. You cannot:
        - Specify joins (views are pre-defined shapes)
        - Add arbitrary filters (keys identify the context)
        - Project fields (policy determines what you see)

    Attributes:
        view: Context view identifier (e.g., "support_case_v3")
        keys: Dictionary identifying the specific context instance
        purpose: Declared purpose for this access (e.g., "support_assist")
        as_of: Optional point-in-time for historical context
        freshness_ms: Maximum acceptable staleness in milliseconds
        include_provenance: Whether to include full provenance metadata
        correlation_id: Optional correlation ID for tracing
        metadata: Additional request metadata

    Example:
        >>> request = ContextRequest(
        ...     view="support_case_v3",
        ...     keys={"case_id": "C-123"},
        ...     purpose="support_assist",
        ... )

        >>> # With time constraints
        >>> request = ContextRequest(
        ...     view="order_history_v2",
        ...     keys={"customer_id": "CUST-456"},
        ...     purpose="fraud_scoring",
        ...     as_of=datetime(2024, 1, 15, 12, 0, 0),
        ...     freshness_ms=5000,  # Data must be no more than 5s stale
        ... )
    """

    view: str
    keys: dict[str, Any]
    purpose: str
    as_of: datetime | None = None
    freshness_ms: int | None = None
    include_provenance: bool = True
    correlation_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate the request after initialization."""
        if not self.view:
            raise ValueError("view is required")
        if not self.keys:
            raise ValueError("keys are required")
        if not self.purpose:
            raise ValueError("purpose is required")

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        result: dict[str, Any] = {
            "view": self.view,
            "keys": self.keys,
            "purpose": self.purpose,
            "include_provenance": self.include_provenance,
        }
        if self.as_of is not None:
            result["as_of"] = self.as_of.isoformat()
        if self.freshness_ms is not None:
            result["freshness_ms"] = self.freshness_ms
        if self.correlation_id is not None:
            result["correlation_id"] = self.correlation_id
        if self.metadata:
            result["metadata"] = self.metadata
        return result

    def with_purpose(self, purpose: str) -> ContextRequest:
        """
        Create a new request with a different purpose.

        Useful when the same context is needed for different purposes
        (which may result in different masking or filtering).
        """
        return ContextRequest(
            view=self.view,
            keys=self.keys,
            purpose=purpose,
            as_of=self.as_of,
            freshness_ms=self.freshness_ms,
            include_provenance=self.include_provenance,
            correlation_id=self.correlation_id,
            metadata=self.metadata.copy(),
        )

    def with_keys(self, **additional_keys: Any) -> ContextRequest:
        """
        Create a new request with additional keys.

        Useful for adding optional keys while keeping required ones.
        """
        merged_keys = {**self.keys, **additional_keys}
        return ContextRequest(
            view=self.view,
            keys=merged_keys,
            purpose=self.purpose,
            as_of=self.as_of,
            freshness_ms=self.freshness_ms,
            include_provenance=self.include_provenance,
            correlation_id=self.correlation_id,
            metadata=self.metadata.copy(),
        )

