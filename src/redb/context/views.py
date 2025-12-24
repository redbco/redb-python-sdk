"""
reDB context views.

Context views define the logical shape of context that can be requested.
Views are NOT tables — they are governed, purpose-aware projections
of data that the mesh assembles from underlying sources.

This module provides utilities for working with view definitions
and discovering available views.

This is a placeholder for the actual implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ViewField:
    """
    A field definition within a context view.

    Describes a single field in a view, including its type,
    sensitivity, and source information.
    """

    name: str
    data_type: str
    description: str | None = None
    sensitivity: str = "internal"
    semantic_type: str | None = None
    required: bool = False


@dataclass(frozen=True)
class ViewDefinition:
    """
    Definition of a context view.

    Views are logical shapes of context. They define:
        - What fields are included
        - What keys identify an instance
        - What purposes can access this view
        - What policies apply

    Views are NOT tables. They may:
        - Span multiple source systems
        - Include computed/derived fields
        - Apply transformations
        - Enforce governance rules

    Attributes:
        name: View identifier (e.g., "support_case_v3")
        version: View version
        description: Human-readable description
        fields: Field definitions
        key_fields: Fields that form the primary key
        allowed_purposes: Purposes allowed to access this view
        tags: Optional tags for categorization
    """

    name: str
    version: str
    description: str | None = None
    fields: list[ViewField] = field(default_factory=list)
    key_fields: list[str] = field(default_factory=list)
    allowed_purposes: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    @property
    def field_names(self) -> list[str]:
        """List of all field names in this view."""
        return [f.name for f in self.fields]

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "fields": [
                {
                    "name": f.name,
                    "data_type": f.data_type,
                    "description": f.description,
                    "sensitivity": f.sensitivity,
                    "semantic_type": f.semantic_type,
                    "required": f.required,
                }
                for f in self.fields
            ],
            "key_fields": self.key_fields,
            "allowed_purposes": self.allowed_purposes,
            "tags": self.tags,
        }


class ViewCatalog:
    """
    Catalog of available context views.

    The mesh maintains a catalog of views that agents can request.
    This class provides methods to discover and inspect available views.

    This is a placeholder implementation.

    Example:
        >>> catalog = ViewCatalog(client)
        >>> views = catalog.list_views()
        >>> for view in views:
        ...     print(f"{view.name}: {view.description}")
    """

    def __init__(self, client: Any = None) -> None:
        """
        Initialize the view catalog.

        Args:
            client: The RedbClient to use for fetching view metadata
        """
        self._client = client
        self._cache: dict[str, ViewDefinition] = {}

    def list_views(self, tags: list[str] | None = None) -> list[ViewDefinition]:
        """
        List available context views.

        Args:
            tags: Optional tags to filter by

        Returns:
            List of ViewDefinition instances
        """
        # TODO: Implement actual catalog fetch
        return list(self._cache.values())

    def get_view(self, name: str) -> ViewDefinition | None:
        """
        Get a specific view definition.

        Args:
            name: View name

        Returns:
            ViewDefinition if found, None otherwise
        """
        # TODO: Implement actual fetch
        return self._cache.get(name)

    def refresh(self) -> None:
        """
        Refresh the view catalog from the mesh.

        Call this to update the local cache with the latest
        view definitions from the mesh.
        """
        # TODO: Implement actual refresh
        pass

