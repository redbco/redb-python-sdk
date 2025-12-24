"""
reDB stream subscriptions.

Subscriptions enable event-driven agent patterns. Agents subscribe
to pools and receive tasks to process. The mesh handles:
    - Load balancing across instances
    - Task assignment and tracking
    - Retry and failure recovery
    - Acknowledgment and offset management

This is NOT a message queue consumer. The mesh abstracts the
underlying event infrastructure.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from redb.client import RedbClient
    from redb.context.bundle import ContextBundle

from redb.streams.events import EventBundle, EventSource


@dataclass
class AgentTask:
    """
    A task assigned to an agent for processing.

    AgentTask wraps an event with task lifecycle management:
        - Access to the triggering event
        - Context expansion for the task
        - Acknowledgment/rejection
        - Timeout handling

    Agents iterate over tasks and process them one at a time
    (or concurrently up to max_inflight).

    Attributes:
        id: Unique task identifier
        event: The triggering event
        subscription: The subscription this task came from
        assigned_at: When the task was assigned
        deadline: When the task times out
        attempt: Attempt number (1-based)
        metadata: Additional task metadata

    Example:
        >>> for task in client.agent(pool="fraud.reviewers", purpose="fraud_review"):
        ...     ctx = task.context(view="fraud_signals_v2")
        ...     decision = run_fraud_model(ctx)
        ...     client.emit("orders.actions", decision, idempotency_key=task.id)
        ...     task.ack()
    """

    id: str
    event: EventBundle
    subscription: StreamSubscription
    assigned_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    deadline: datetime | None = None
    attempt: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

    def context(
        self,
        view: str,
        keys: dict[str, Any] | None = None,
        **extra_keys: Any,
    ) -> ContextBundle:
        """
        Fetch context for this task.

        Uses the subscription's purpose and optionally derives keys
        from the event payload.

        Args:
            view: The context view to fetch
            keys: Explicit keys (defaults to deriving from event)
            **extra_keys: Additional keys to merge

        Returns:
            ContextBundle for this task

        Example:
            >>> ctx = task.context(view="fraud_signals_v2")
            >>> # Or with explicit keys
            >>> ctx = task.context(view="order_v2", keys={"order_id": task.event["order_id"]})
        """
        # Derive keys from event if not provided
        actual_keys = keys or {}
        if not actual_keys:
            # Try to extract keys from event payload
            hints = self.event.context_hints
            actual_keys = hints.copy() if hints else self.event.payload.copy()

        actual_keys.update(extra_keys)

        return self.subscription._client.context.fetch(
            view=view,
            keys=actual_keys,
            purpose=self.subscription.purpose,
        )

    def ack(self) -> None:
        """
        Acknowledge successful processing of this task.

        Call this after successfully processing the task.
        The mesh will mark the task complete and not redeliver it.
        """
        # TODO: Implement actual acknowledgment
        self.subscription._ack_task(self)

    def reject(self, reason: str | None = None, retry: bool = True) -> None:
        """
        Reject this task.

        Call this if processing fails. The mesh will either:
        - Retry the task (if retry=True and attempts remain)
        - Move to dead letter (if retry=False or max attempts reached)

        Args:
            reason: Optional reason for rejection
            retry: Whether to allow retry (default: True)
        """
        # TODO: Implement actual rejection
        self.subscription._reject_task(self, reason=reason, retry=retry)

    @property
    def is_expired(self) -> bool:
        """Whether this task has exceeded its deadline."""
        if self.deadline is None:
            return False
        return datetime.now(timezone.utc) > self.deadline


class StreamSubscription:
    """
    A subscription to an agent pool.

    StreamSubscription is an iterator that yields tasks assigned
    to this agent instance. The mesh manages task distribution
    across all instances subscribed to the same pool.

    Attributes:
        client: The RedbClient
        pool: Agent pool identifier
        purpose: Declared purpose for processing
        max_inflight: Maximum concurrent tasks
        timeout_ms: Task timeout

    Example:
        >>> subscription = client.streams.subscribe(
        ...     pool="fraud.reviewers",
        ...     purpose="fraud_review",
        ...     max_inflight=5,
        ... )
        >>> for task in subscription:
        ...     process(task)
        ...     task.ack()
    """

    def __init__(
        self,
        client: RedbClient,
        pool: str,
        purpose: str,
        max_inflight: int = 1,
        timeout_ms: int | None = None,
    ) -> None:
        """
        Initialize a subscription.

        Args:
            client: The RedbClient
            pool: Agent pool identifier
            purpose: Declared purpose
            max_inflight: Maximum concurrent tasks
            timeout_ms: Task timeout in milliseconds
        """
        self._client = client
        self.pool = pool
        self.purpose = purpose
        self.max_inflight = max_inflight
        self.timeout_ms = timeout_ms
        self._active = True
        self._inflight: dict[str, AgentTask] = {}

    def __iter__(self) -> Iterator[AgentTask]:
        """Iterate over assigned tasks."""
        return self

    def __next__(self) -> AgentTask:
        """Get the next assigned task."""
        if not self._active:
            raise StopIteration

        # TODO: Implement actual task fetching from mesh
        # For now, raise StopIteration to end iteration
        raise StopIteration

    def _ack_task(self, task: AgentTask) -> None:
        """Internal method to acknowledge a task."""
        # TODO: Implement actual acknowledgment
        self._inflight.pop(task.id, None)

    def _reject_task(
        self,
        task: AgentTask,
        reason: str | None = None,
        retry: bool = True,
    ) -> None:
        """Internal method to reject a task."""
        # TODO: Implement actual rejection
        self._inflight.pop(task.id, None)

    def pause(self) -> None:
        """Pause receiving new tasks."""
        self._active = False

    def resume(self) -> None:
        """Resume receiving tasks."""
        self._active = True

    def close(self) -> None:
        """Close the subscription."""
        self._active = False
        # TODO: Implement graceful closure

    @property
    def inflight_count(self) -> int:
        """Number of tasks currently being processed."""
        return len(self._inflight)


class MockSubscription(StreamSubscription):
    """
    Mock subscription for testing.

    Yields pre-defined events for testing agent code without
    connecting to the actual mesh.

    Example:
        >>> events = [
        ...     {"event_id": "1", "event_type": "order.created", "payload": {"order_id": "ORD-1"}},
        ...     {"event_id": "2", "event_type": "order.created", "payload": {"order_id": "ORD-2"}},
        ... ]
        >>> subscription = MockSubscription(events=events, purpose="test")
        >>> for task in subscription:
        ...     print(task.event.payload)
        ...     task.ack()
    """

    def __init__(
        self,
        events: list[dict[str, Any]],
        purpose: str = "test",
        pool: str = "mock.pool",
    ) -> None:
        """
        Initialize mock subscription.

        Args:
            events: List of event dictionaries to yield
            purpose: Purpose for context fetches
            pool: Mock pool name
        """
        # Don't call super().__init__ since we don't have a real client
        self.pool = pool
        self.purpose = purpose
        self.max_inflight = 1
        self.timeout_ms = None
        self._active = True
        self._inflight: dict[str, AgentTask] = {}
        self._events = iter(events)
        self._client: Any = None

    def __next__(self) -> AgentTask:
        """Get the next mock task."""
        if not self._active:
            raise StopIteration

        try:
            event_data = next(self._events)
        except StopIteration:
            raise StopIteration from None

        # Create event from dict
        event = EventBundle(
            event_id=event_data.get("event_id", str(uuid.uuid4())),
            event_type=event_data.get("event_type", "mock.event"),
            payload=event_data.get("payload", {}),
            source=EventSource(product="mock"),
            context_hints=event_data.get("context_hints", {}),
        )

        task = AgentTask(
            id=f"task-{event.event_id}",
            event=event,
            subscription=self,
        )
        self._inflight[task.id] = task
        return task

