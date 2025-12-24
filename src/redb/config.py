"""
reDB SDK configuration.

Configuration is explicit and declarative. The SDK does not read from
environment variables or configuration files by default — all configuration
must be passed explicitly to maintain clarity and auditability.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class TlsConfig:
    """
    TLS configuration for secure mesh connections.

    Attributes:
        enabled: Whether TLS is enabled (default: True in production)
        ca_cert_path: Path to CA certificate for server verification
        client_cert_path: Path to client certificate for mTLS
        client_key_path: Path to client private key for mTLS
        verify_server: Whether to verify server certificate (default: True)
    """

    enabled: bool = True
    ca_cert_path: str | None = None
    client_cert_path: str | None = None
    client_key_path: str | None = None
    verify_server: bool = True


@dataclass(frozen=True)
class RetryConfig:
    """
    Retry configuration for transient failures.

    The SDK uses exponential backoff with jitter for retries.

    Attributes:
        max_attempts: Maximum number of retry attempts (default: 3)
        initial_backoff_ms: Initial backoff in milliseconds (default: 100)
        max_backoff_ms: Maximum backoff in milliseconds (default: 10000)
        backoff_multiplier: Multiplier for exponential backoff (default: 2.0)
    """

    max_attempts: int = 3
    initial_backoff_ms: int = 100
    max_backoff_ms: int = 10000
    backoff_multiplier: float = 2.0


@dataclass(frozen=True)
class RedbConfig:
    """
    Main configuration for the reDB SDK.

    This configuration is immutable once created. All values must be
    provided explicitly — the SDK does not read from environment variables
    or configuration files by default.

    Example:
        >>> config = RedbConfig(
        ...     mesh_url="redb://mesh.example.com:9090",
        ...     tenant_id="acme-corp",
        ...     app_id="fraud-detector",
        ...     environment="production",
        ... )
        >>> client = RedbClient.connect(config=config)

    Attributes:
        mesh_url: URL of the reDB mesh endpoint (required)
        tenant_id: Tenant identifier for multi-tenant deployments
        app_id: Application identifier (registered with the mesh)
        app_name: Human-readable application name
        environment: Deployment environment (e.g., "production", "staging")
        tls: TLS configuration for secure connections
        retry: Retry configuration for transient failures
        timeout_ms: Default timeout for requests in milliseconds
        metadata: Additional metadata to include with requests
    """

    mesh_url: str
    tenant_id: str | None = None
    app_id: str | None = None
    app_name: str | None = None
    environment: str = "development"
    tls: TlsConfig = field(default_factory=TlsConfig)
    retry: RetryConfig = field(default_factory=RetryConfig)
    timeout_ms: int = 30000
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate configuration after initialization."""
        if not self.mesh_url:
            from redb.exceptions import ConfigurationError

            raise ConfigurationError("mesh_url is required")

        if not self.mesh_url.startswith(("redb://", "redbs://", "grpc://", "grpcs://")):
            from redb.exceptions import ConfigurationError

            raise ConfigurationError(
                f"Invalid mesh_url scheme: {self.mesh_url}. "
                "Expected redb://, redbs://, grpc://, or grpcs://"
            )

    def with_overrides(self, **kwargs: Any) -> RedbConfig:
        """
        Create a new config with the specified overrides.

        Returns a new immutable config instance with the specified
        values overridden. Original config is unchanged.
        """
        return RedbConfig(
            mesh_url=kwargs.get("mesh_url", self.mesh_url),
            tenant_id=kwargs.get("tenant_id", self.tenant_id),
            app_id=kwargs.get("app_id", self.app_id),
            app_name=kwargs.get("app_name", self.app_name),
            environment=kwargs.get("environment", self.environment),
            tls=kwargs.get("tls", self.tls),
            retry=kwargs.get("retry", self.retry),
            timeout_ms=kwargs.get("timeout_ms", self.timeout_ms),
            metadata=kwargs.get("metadata", self.metadata.copy()),
        )

