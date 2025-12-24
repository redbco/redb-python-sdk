"""
reDB emit module.

Agents emit facts and actions into the mesh rather than mutating
databases directly. The mesh routes emissions to the appropriate
data products and maintains full provenance.

This module provides:
    - Emitter: Emit actions and facts to data products
    - Emission: A pending or completed emission

Emissions are NOT database writes. The mesh:
    - Validates against product schemas
    - Enforces governance policies
    - Routes to appropriate consumers
    - Maintains audit trails
"""

from redb.emit.emitter import Emission, Emitter

__all__ = [
    "Emission",
    "Emitter",
]

