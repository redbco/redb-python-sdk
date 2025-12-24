"""
reDB identity types.

Defines AppIdentity and InstanceIdentity — the two-level identity model
used by the reDB mesh to track and govern client access.

AppIdentity identifies the application itself (tenant, app, environment).
InstanceIdentity identifies this specific running instance of that application.

Together, they enable the mesh to:
    - Apply per-application policies
    - Track per-instance behavior
    - Load-balance across instances
    - Audit down to the exact runtime
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from redb.config import RedbConfig


@dataclass(frozen=True)
class AppIdentity:
    """
    Application-level identity for the reDB mesh.

    AppIdentity identifies the application connecting to the mesh.
    It is typically consistent across all instances of the same application
    and is used for:
        - Policy enforcement at the application level
        - Quota management
        - Audit grouping

    Attributes:
        tenant_id: The tenant this application belongs to (multi-tenant deployments)
        app_id: Unique identifier for this application (registered with mesh)
        app_name: Human-readable name for this application
        environment: Deployment environment (e.g., "production", "staging", "dev")
        version: Application version string
        build_metadata: Optional build metadata (commit hash, build number, etc.)

    Example:
        >>> app = AppIdentity(
        ...     tenant_id="acme-corp",
        ...     app_id="fraud-detector",
        ...     app_name="Fraud Detection Agent",
        ...     environment="production",
        ...     version="2.1.0",
        ... )
    """

    tenant_id: str | None = None
    app_id: str | None = None
    app_name: str | None = None
    environment: str = "development"
    version: str | None = None
    build_metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_config(cls, config: RedbConfig) -> AppIdentity:
        """
        Create AppIdentity from SDK configuration.

        Args:
            config: The RedbConfig instance

        Returns:
            AppIdentity populated from config values
        """
        return cls(
            tenant_id=config.tenant_id,
            app_id=config.app_id,
            app_name=config.app_name,
            environment=config.environment,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "tenant_id": self.tenant_id,
            "app_id": self.app_id,
            "app_name": self.app_name,
            "environment": self.environment,
            "version": self.version,
            "build_metadata": self.build_metadata,
        }


@dataclass(frozen=True)
class InstanceIdentity:
    """
    Instance-level identity for the reDB mesh.

    InstanceIdentity identifies this specific running instance of an application.
    Each time an application starts, it should generate a new InstanceIdentity.

    This enables the mesh to:
        - Track individual instances separately
        - Load-balance tasks across instances
        - Handle instance failures gracefully
        - Audit per-instance behavior

    Attributes:
        instance_id: Unique identifier for this instance (typically a UUID)
        agent_id: Optional agent identifier within this instance
        agent_role: Optional role/purpose of this agent instance
        started_at: When this instance started
        hostname: Optional hostname for debugging
        metadata: Additional instance metadata

    Example:
        >>> instance = InstanceIdentity.generate()
        >>> print(instance.instance_id)  # e.g., "550e8400-e29b-41d4-a716-446655440000"

        >>> instance = InstanceIdentity(
        ...     instance_id="fraud-agent-1",
        ...     agent_role="fraud_review",
        ... )
    """

    instance_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    agent_id: str | None = None
    agent_role: str | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    hostname: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def generate(
        cls,
        agent_id: str | None = None,
        agent_role: str | None = None,
        hostname: str | None = None,
    ) -> InstanceIdentity:
        """
        Generate a new instance identity.

        Creates a new identity with a fresh UUID and current timestamp.
        Call this once per application instance at startup.

        Args:
            agent_id: Optional agent identifier
            agent_role: Optional agent role
            hostname: Optional hostname (auto-detected if not provided)

        Returns:
            New InstanceIdentity instance
        """
        actual_hostname = hostname
        if actual_hostname is None:
            try:
                import socket

                actual_hostname = socket.gethostname()
            except Exception:
                actual_hostname = None

        return cls(
            instance_id=str(uuid.uuid4()),
            agent_id=agent_id,
            agent_role=agent_role,
            started_at=datetime.now(timezone.utc),
            hostname=actual_hostname,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "instance_id": self.instance_id,
            "agent_id": self.agent_id,
            "agent_role": self.agent_role,
            "started_at": self.started_at.isoformat(),
            "hostname": self.hostname,
            "metadata": self.metadata,
        }

    def with_agent(self, agent_id: str, role: str | None = None) -> InstanceIdentity:
        """
        Create a new identity with agent information.

        Returns a new InstanceIdentity with the same instance_id but
        with agent information added. Useful when a single instance
        runs multiple agents.

        Args:
            agent_id: The agent identifier
            role: Optional agent role

        Returns:
            New InstanceIdentity with agent information
        """
        return InstanceIdentity(
            instance_id=self.instance_id,
            agent_id=agent_id,
            agent_role=role,
            started_at=self.started_at,
            hostname=self.hostname,
            metadata=self.metadata.copy(),
        )

