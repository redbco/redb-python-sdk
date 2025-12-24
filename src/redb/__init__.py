"""
reDB Python SDK - Context delivery for autonomous agents.

This SDK is NOT an ORM. It delivers governed, explainable context to autonomous
agents and scales them by design.

Core primitives:
    - RedbClient: Main entry point for interacting with the reDB mesh
    - ContextRequest: Declares intent to fetch context
    - ContextBundle: Contains schema-aware, policy-enforced context data
    - EventBundle: Represents events for agent triggers
    - Emitter: Emits actions and facts back into the mesh

Example:
    >>> from redb import RedbClient, ContextRequest
    >>> client = RedbClient.connect(mesh_url="redb://localhost:9090")
    >>> ctx = client.context.fetch(
    ...     view="support_case_v3",
    ...     keys={"case_id": "C-123"},
    ...     purpose="support_assist"
    ... )
"""

from redb.client import RedbClient
from redb.config import RedbConfig
from redb.context.bundle import ContextBundle
from redb.context.request import ContextRequest
from redb.emit.emitter import Emitter
from redb.exceptions import (
    ContextNotFoundError,
    EmitError,
    PolicyViolationError,
    RedbError,
    TransportError,
)
from redb.identity.identity import AppIdentity, InstanceIdentity
from redb.streams.events import EventBundle

__version__ = "0.1.0"

__all__ = [
    # Client
    "RedbClient",
    "RedbConfig",
    # Context
    "ContextRequest",
    "ContextBundle",
    # Identity
    "AppIdentity",
    "InstanceIdentity",
    # Streams
    "EventBundle",
    # Emit
    "Emitter",
    # Exceptions
    "RedbError",
    "ContextNotFoundError",
    "PolicyViolationError",
    "TransportError",
    "EmitError",
]

