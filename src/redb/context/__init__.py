"""
reDB context module.

Context is the core concept of the reDB SDK. Instead of fetching raw tables
or objects, agents request purpose-bound context views.

A context view is NOT a table. It is a logical, governed shape of data
that the mesh assembles from underlying sources, applies policies to,
and delivers with full metadata.

This module provides:
    - ContextRequest: Declares intent to fetch context
    - ContextBundle: The result of a context fetch, including data and metadata
    - Views: Context view definitions and metadata

This is NOT an ORM. There are no models, no sessions, no persistence.
"""

from redb.context.bundle import ContextBundle, FieldMetadata, Provenance, SchemaInfo
from redb.context.request import ContextRequest

__all__ = [
    "ContextBundle",
    "ContextRequest",
    "FieldMetadata",
    "Provenance",
    "SchemaInfo",
]

