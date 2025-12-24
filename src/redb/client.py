"""
reDB SDK main client.

The RedbClient is the primary entry point for interacting with the reDB mesh.
It provides access to context, streams, and emission capabilities through
explicit, purpose-bound APIs.

This is NOT an ORM client. There are no sessions, no implicit state,
and no object-relational mapping. The client delivers context to agents.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

from redb.config import RedbConfig
from redb.context.bundle import ContextBundle
from redb.context.request import ContextRequest
from redb.emit.emitter import Emitter
from redb.identity.identity import AppIdentity, InstanceIdentity
from redb.identity.instance import InstanceRegistration
from redb.streams.subscription import AgentTask, StreamSubscription

if TYPE_CHECKING:
    from datetime import datetime


class ContextAccessor:
    """
    Accessor for context operations.

    Accessed via `client.context`. Provides methods for fetching
    context bundles from the mesh.

    This is NOT a query builder. You do not compose queries here.
    You request purpose-bound context views.
    """

    def __init__(self, client: RedbClient) -> None:
        self._client = client

    def fetch(
        self,
        view: str,
        keys: dict[str, Any],
        purpose: str,
        *,
        as_of: datetime | None = None,
        freshness_ms: int | None = None,
        include_provenance: bool = True,
    ) -> ContextBundle:
        """
        Fetch a context bundle from the mesh.

        This is the primary method for obtaining context. You specify:
        - A view (not a table) that represents a logical context shape
        - Keys that identify the specific context instance
        - A purpose that explains why you need this context

        The mesh enforces policies based on the purpose and returns
        a bundle that includes schema, data, masking information,
        and provenance.

        Args:
            view: The context view identifier (e.g., "support_case_v3")
            keys: Dictionary of key-value pairs identifying the context
            purpose: The declared purpose for this access (e.g., "support_assist")
            as_of: Optional point-in-time for historical context
            freshness_ms: Maximum acceptable staleness in milliseconds
            include_provenance: Whether to include full provenance (default: True)

        Returns:
            ContextBundle containing the requested context with metadata

        Raises:
            ContextNotFoundError: If the view/keys combination doesn't exist
            PolicyViolationError: If the purpose is not allowed for this context
            TransportError: If communication with the mesh fails

        Example:
            >>> ctx = client.context.fetch(
            ...     view="support_case_v3",
            ...     keys={"case_id": "C-123"},
            ...     purpose="support_assist"
            ... )
            >>> print(ctx.schema.fields)
            >>> print(ctx.provenance.sources)
        """
        request = ContextRequest(
            view=view,
            keys=keys,
            purpose=purpose,
            as_of=as_of,
            freshness_ms=freshness_ms,
            include_provenance=include_provenance,
        )
        return self._client._fetch_context(request)


class StreamsAccessor:
    """
    Accessor for stream operations.

    Accessed via `client.streams`. Provides methods for subscribing
    to event streams that trigger agent work.

    This is NOT a message queue client. The mesh manages load balancing,
    retries, and exactly-once semantics.
    """

    def __init__(self, client: RedbClient) -> None:
        self._client = client

    def subscribe(
        self,
        pool: str,
        purpose: str,
        *,
        max_inflight: int = 1,
        timeout_ms: int | None = None,
    ) -> StreamSubscription:
        """
        Subscribe to an agent pool for event-driven work.

        The mesh manages task distribution across all instances subscribed
        to the same pool. Tasks are load-balanced and retried automatically.

        Args:
            pool: The agent pool identifier (e.g., "fraud.reviewers")
            purpose: The declared purpose for processing these events
            max_inflight: Maximum concurrent tasks per instance (default: 1)
            timeout_ms: Task timeout in milliseconds (mesh default if None)

        Returns:
            StreamSubscription that yields tasks to process

        Example:
            >>> subscription = client.streams.subscribe(
            ...     pool="fraud.reviewers",
            ...     purpose="fraud_review"
            ... )
            >>> for task in subscription:
            ...     ctx = task.context(view="fraud_signals_v2")
            ...     # Process and acknowledge
            ...     task.ack()
        """
        return StreamSubscription(
            client=self._client,
            pool=pool,
            purpose=purpose,
            max_inflight=max_inflight,
            timeout_ms=timeout_ms,
        )


class RedbClient:
    """
    Main client for the reDB mesh.

    The RedbClient is the primary entry point for agents to interact
    with the reDB mesh. It provides:

    - Context fetching via `client.context.fetch(...)`
    - Event subscriptions via `client.streams.subscribe(...)`
    - Fact/action emission via `client.emit(...)`
    - Agent iteration via `client.agent(...)`

    The client is instance-aware. When connected, it registers with
    the mesh as a specific application instance, enabling:
    - Per-instance load balancing
    - Instance-level audit trails
    - Graceful shutdown and task redistribution

    This is NOT an ORM. There are no models, no sessions, no persistence.
    The client delivers governed context to autonomous agents.

    Example:
        >>> client = RedbClient.connect(
        ...     mesh_url="redb://mesh.example.com:9090",
        ...     tenant_id="acme-corp",
        ...     app_id="fraud-detector",
        ... )
        >>>
        >>> # Fetch context
        >>> ctx = client.context.fetch(
        ...     view="order_v2",
        ...     keys={"order_id": "ORD-123"},
        ...     purpose="fraud_scoring"
        ... )
        >>>
        >>> # Emit a decision
        >>> client.emit(
        ...     product="orders.actions",
        ...     event={"order_id": "ORD-123", "action": "FLAG"},
        ...     idempotency_key="decision-abc123"
        ... )
    """

    def __init__(
        self,
        config: RedbConfig,
        *,
        app_identity: AppIdentity | None = None,
        instance_identity: InstanceIdentity | None = None,
    ) -> None:
        """
        Initialize the client (prefer using RedbClient.connect()).

        Args:
            config: SDK configuration
            app_identity: Application identity (auto-generated if not provided)
            instance_identity: Instance identity (auto-generated if not provided)
        """
        self._config = config
        self._app_identity = app_identity or AppIdentity.from_config(config)
        self._instance_identity = instance_identity or InstanceIdentity.generate()
        self._registration: InstanceRegistration | None = None
        self._connected = False

        # Accessors
        self._context = ContextAccessor(self)
        self._streams = StreamsAccessor(self)
        self._emitter = Emitter(self)

    @classmethod
    def connect(
        cls,
        mesh_url: str | None = None,
        *,
        config: RedbConfig | None = None,
        tenant_id: str | None = None,
        app_id: str | None = None,
        app_name: str | None = None,
        environment: str = "development",
    ) -> RedbClient:
        """
        Connect to the reDB mesh.

        This is the recommended way to create a client. It establishes
        a connection and registers this instance with the mesh.

        Args:
            mesh_url: URL of the reDB mesh endpoint
            config: Full configuration object (alternative to individual params)
            tenant_id: Tenant identifier
            app_id: Application identifier
            app_name: Human-readable application name
            environment: Deployment environment

        Returns:
            Connected RedbClient instance

        Raises:
            ConfigurationError: If configuration is invalid
            TransportError: If connection fails
            IdentityError: If instance registration fails

        Example:
            >>> client = RedbClient.connect(
            ...     mesh_url="redb://localhost:9090",
            ...     app_id="my-agent",
            ... )
        """
        if config is None:
            if mesh_url is None:
                from redb.exceptions import ConfigurationError

                raise ConfigurationError("Either mesh_url or config must be provided")
            config = RedbConfig(
                mesh_url=mesh_url,
                tenant_id=tenant_id,
                app_id=app_id,
                app_name=app_name,
                environment=environment,
            )

        client = cls(config)
        client._connect()
        return client

    def _connect(self) -> None:
        """
        Establish connection to the mesh.

        Internal method that handles the actual connection and registration.
        """
        # TODO: Implement actual gRPC connection
        # TODO: Register instance with mesh
        self._registration = InstanceRegistration(
            app_identity=self._app_identity,
            instance_identity=self._instance_identity,
        )
        self._connected = True

    @property
    def context(self) -> ContextAccessor:
        """Access context operations."""
        return self._context

    @property
    def streams(self) -> StreamsAccessor:
        """Access stream operations."""
        return self._streams

    @property
    def app_identity(self) -> AppIdentity:
        """The application identity for this client."""
        return self._app_identity

    @property
    def instance_identity(self) -> InstanceIdentity:
        """The instance identity for this client."""
        return self._instance_identity

    @property
    def is_connected(self) -> bool:
        """Whether the client is connected to the mesh."""
        return self._connected

    def _fetch_context(self, request: ContextRequest) -> ContextBundle:
        """
        Internal method to fetch context from the mesh.

        Args:
            request: The context request

        Returns:
            ContextBundle with the requested context
        """
        # TODO: Implement actual mesh communication
        # This is a placeholder that returns a mock bundle
        return ContextBundle.empty(
            view=request.view,
            keys=request.keys,
            purpose=request.purpose,
        )

    def emit(
        self,
        product: str,
        event: dict[str, Any],
        *,
        idempotency_key: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """
        Emit an action or fact to the mesh.

        Agents emit facts (observations) and actions (decisions) rather
        than mutating databases directly. The mesh routes emissions to
        the appropriate data products and maintains full provenance.

        Args:
            product: Target data product (e.g., "orders.actions")
            event: The event payload to emit
            idempotency_key: Optional key for exactly-once delivery
            metadata: Optional metadata to include with the emission

        Raises:
            EmitError: If emission fails (validation, routing, etc.)
            TransportError: If communication with the mesh fails

        Example:
            >>> client.emit(
            ...     product="orders.actions",
            ...     event={
            ...         "order_id": "ORD-123",
            ...         "action": "FLAG_FOR_REVIEW",
            ...         "confidence": 0.93
            ...     },
            ...     idempotency_key="decision-abc123"
            ... )
        """
        self._emitter.emit(
            product=product,
            event=event,
            idempotency_key=idempotency_key,
            metadata=metadata,
        )

    def agent(
        self,
        pool: str,
        purpose: str,
        *,
        max_inflight: int = 1,
        timeout_ms: int | None = None,
    ) -> Iterator[AgentTask]:
        """
        Iterate over tasks assigned to this agent instance.

        This is the primary pattern for building event-driven agents.
        The mesh assigns tasks to instances, load-balances across the pool,
        and handles retries and failure recovery.

        Args:
            pool: The agent pool identifier (e.g., "fraud.reviewers")
            purpose: The declared purpose for processing
            max_inflight: Maximum concurrent tasks (default: 1)
            timeout_ms: Task timeout in milliseconds

        Yields:
            AgentTask instances to process

        Example:
            >>> for task in client.agent(pool="fraud.reviewers", purpose="fraud_review"):
            ...     ctx = task.context(view="fraud_signals_v2")
            ...     decision = run_fraud_model(ctx)
            ...     client.emit("orders.actions", decision, idempotency_key=task.id)
            ...     task.ack()
        """
        subscription = self.streams.subscribe(
            pool=pool,
            purpose=purpose,
            max_inflight=max_inflight,
            timeout_ms=timeout_ms,
        )
        yield from subscription

    @contextmanager
    def managed(self) -> Iterator[RedbClient]:
        """
        Context manager for automatic connection lifecycle.

        Ensures the client is properly disconnected when done,
        even if an exception occurs.

        Example:
            >>> with RedbClient.connect(...).managed() as client:
            ...     ctx = client.context.fetch(...)
        """
        try:
            yield self
        finally:
            self.disconnect()

    def disconnect(self) -> None:
        """
        Disconnect from the mesh.

        Gracefully shuts down the connection, deregisters the instance,
        and releases any held resources. In-flight tasks are released
        back to the pool for redistribution.
        """
        # TODO: Implement graceful shutdown
        # - Complete or release in-flight tasks
        # - Deregister instance
        # - Close gRPC channel
        self._connected = False
        self._registration = None

    def __repr__(self) -> str:
        status = "connected" if self._connected else "disconnected"
        return (
            f"RedbClient("
            f"mesh_url={self._config.mesh_url!r}, "
            f"app_id={self._app_identity.app_id!r}, "
            f"instance_id={self._instance_identity.instance_id!r}, "
            f"status={status})"
        )

