"""
reDB identity module.

Manages application and instance identity for the reDB mesh.
The mesh is instance-aware — every SDK client registers as a specific
application instance with its own identity.

This enables:
    - Per-instance load balancing
    - Instance-level audit trails
    - Graceful shutdown and task redistribution
    - Fine-grained governance and quotas

Core types:
    - AppIdentity: Identifies the application (tenant, app, environment)
    - InstanceIdentity: Identifies this specific running instance
    - InstanceRegistration: The result of registering with the mesh
"""

from redb.identity.identity import AppIdentity, InstanceIdentity
from redb.identity.instance import InstanceRegistration
from redb.identity.signing import IdentitySigner

__all__ = [
    "AppIdentity",
    "IdentitySigner",
    "InstanceIdentity",
    "InstanceRegistration",
]

