"""
reDB SDK exceptions.

All exceptions raised by the SDK inherit from RedbError.
These exceptions are designed to be explicit about failure modes
without exposing internal implementation details.
"""

from __future__ import annotations

from typing import Any


class RedbError(Exception):
    """
    Base exception for all reDB SDK errors.

    All SDK-specific exceptions inherit from this class, making it easy
    to catch any SDK error with a single except clause.
    """

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.message!r}, details={self.details!r})"


class TransportError(RedbError):
    """
    Raised when communication with the reDB mesh fails.

    This includes network errors, connection timeouts, and protocol errors.
    The SDK does not expose raw gRPC errors; they are wrapped in this exception.
    """

    pass


class ContextNotFoundError(RedbError):
    """
    Raised when a requested context view or key combination does not exist.

    This is NOT a query failure — it means the requested context is not
    available in the mesh for the given keys and purpose.
    """

    def __init__(
        self,
        message: str,
        view: str | None = None,
        keys: dict[str, Any] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, details)
        self.view = view
        self.keys = keys or {}


class PolicyViolationError(RedbError):
    """
    Raised when a context request violates governance policies.

    The mesh enforces policies on data access. This exception is raised when:
    - The stated purpose is not allowed for the requested view
    - The identity does not have access to the requested context
    - Required consent or authorization is missing

    The exception includes details about which policy was violated
    and (when permitted) guidance on how to resolve it.
    """

    def __init__(
        self,
        message: str,
        policy_id: str | None = None,
        reason: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, details)
        self.policy_id = policy_id
        self.reason = reason


class EmitError(RedbError):
    """
    Raised when emission of an action or fact fails.

    This can occur due to:
    - Schema validation failures
    - Idempotency conflicts
    - Target product not accepting emissions
    - Rate limiting
    """

    def __init__(
        self,
        message: str,
        product: str | None = None,
        idempotency_key: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, details)
        self.product = product
        self.idempotency_key = idempotency_key


class SubscriptionError(RedbError):
    """
    Raised when a stream subscription fails.

    This includes failures to subscribe, acknowledge, or manage offsets.
    """

    def __init__(
        self,
        message: str,
        pool: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, details)
        self.pool = pool


class IdentityError(RedbError):
    """
    Raised when identity registration or validation fails.

    The mesh requires every SDK instance to register with a valid identity.
    This exception is raised when registration fails or identity is invalid.
    """

    pass


class ConfigurationError(RedbError):
    """
    Raised when SDK configuration is invalid.

    This includes missing required configuration, invalid URLs,
    and incompatible option combinations.
    """

    pass

