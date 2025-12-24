"""
reDB context bundle.

ContextBundle is the result of a context fetch. It contains not just
the data, but rich metadata about the context:
    - Schema and type information
    - Policy effects (what was masked, why)
    - Provenance (where the data came from)
    - Snapshot semantics (when, freshness)

This allows agents to reason safely about what they received,
not just consume it blindly.

This is NOT an entity or model. It is a snapshot of governed context.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class MaskingType(Enum):
    """
    Types of masking that can be applied to fields.

    When policy requires data to be masked, the mesh indicates
    what type of masking was applied.
    """

    NONE = "none"
    REDACTED = "redacted"  # Field value replaced with placeholder
    HASHED = "hashed"  # Field value replaced with hash
    TRUNCATED = "truncated"  # Field value truncated
    GENERALIZED = "generalized"  # Field value generalized (e.g., zip -> region)
    NOISE_ADDED = "noise_added"  # Statistical noise added
    OMITTED = "omitted"  # Field entirely omitted from response


class SensitivityLevel(Enum):
    """
    Sensitivity classification for fields.

    The mesh classifies data by sensitivity to support governance.
    """

    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"  # PII, PHI, financial
    PRIVILEGED = "privileged"  # Requires explicit consent


@dataclass(frozen=True)
class FieldMetadata:
    """
    Metadata about a single field in the context bundle.

    Each field carries metadata about:
        - Its type and semantic meaning
        - Sensitivity classification
        - Any masking applied
        - Lineage (source of this field)

    Attributes:
        name: Field name
        data_type: Logical data type (string, integer, etc.)
        sensitivity: Sensitivity classification
        masking: Type of masking applied (if any)
        masking_reason: Why masking was applied
        semantic_type: Semantic type (email, phone, ssn, etc.)
        source: Source system/table for this field
        is_nullable: Whether the field can be null
    """

    name: str
    data_type: str
    sensitivity: SensitivityLevel = SensitivityLevel.INTERNAL
    masking: MaskingType = MaskingType.NONE
    masking_reason: str | None = None
    semantic_type: str | None = None
    source: str | None = None
    is_nullable: bool = True

    @property
    def is_masked(self) -> bool:
        """Whether this field has any masking applied."""
        return self.masking != MaskingType.NONE

    @property
    def is_sensitive(self) -> bool:
        """Whether this field is classified as sensitive."""
        return self.sensitivity in (
            SensitivityLevel.RESTRICTED,
            SensitivityLevel.PRIVILEGED,
        )


@dataclass(frozen=True)
class SchemaInfo:
    """
    Schema information for a context bundle.

    Describes the shape of the context, including all fields
    and their metadata.

    Attributes:
        view: The view name this schema describes
        version: Schema version
        fields: Field metadata indexed by field name
        description: Human-readable description
    """

    view: str
    version: str
    fields: dict[str, FieldMetadata]
    description: str | None = None

    @property
    def field_names(self) -> list[str]:
        """List of all field names in the schema."""
        return list(self.fields.keys())

    @property
    def masked_fields(self) -> list[str]:
        """List of field names that have masking applied."""
        return [name for name, meta in self.fields.items() if meta.is_masked]

    @property
    def sensitive_fields(self) -> list[str]:
        """List of field names classified as sensitive."""
        return [name for name, meta in self.fields.items() if meta.is_sensitive]


@dataclass(frozen=True)
class ProvenanceSource:
    """
    A single source in the provenance chain.

    Tracks where a piece of data originated from.
    """

    system: str  # Source system identifier
    dataset: str | None = None  # Dataset/table name
    timestamp: datetime | None = None  # When data was captured
    version: str | None = None  # Data version/snapshot ID


@dataclass(frozen=True)
class Provenance:
    """
    Provenance information for a context bundle.

    Tracks the lineage and history of the data:
        - Where it came from
        - How it was assembled
        - When it was captured

    This enables agents to reason about data trustworthiness
    and supports audit requirements.

    Attributes:
        sources: List of source systems that contributed to this context
        assembled_at: When the context was assembled by the mesh
        mesh_version: Version of the mesh that assembled this context
        request_id: Unique identifier for this request
        policies_applied: List of policy IDs that were applied
    """

    sources: list[ProvenanceSource] = field(default_factory=list)
    assembled_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    mesh_version: str | None = None
    request_id: str | None = None
    policies_applied: list[str] = field(default_factory=list)

    @property
    def source_systems(self) -> list[str]:
        """List of unique source systems."""
        return list({s.system for s in self.sources})


@dataclass
class ContextBundle:
    """
    The result of a context fetch from the reDB mesh.

    ContextBundle contains:
        - The actual data (fields and values)
        - Rich schema information
        - Policy effects (masking, filtering)
        - Provenance and lineage

    This is NOT an entity or model. You cannot:
        - Modify and save it back
        - Lazy-load related data
        - Manage it in a session

    It is a governed, immutable snapshot of context.

    Attributes:
        view: The view name that was fetched
        keys: The keys used to identify this context
        purpose: The purpose declared in the request
        schema: Schema information for this bundle
        data: The actual field values
        provenance: Provenance information
        snapshot_time: When this snapshot was taken
        freshness_ms: Age of the data in milliseconds
        warnings: Any warnings about the context

    Example:
        >>> ctx = client.context.fetch(
        ...     view="support_case_v3",
        ...     keys={"case_id": "C-123"},
        ...     purpose="support_assist"
        ... )
        >>> print(ctx.data["customer_name"])
        >>> print(ctx.schema.masked_fields)
        >>> print(ctx.provenance.sources)
    """

    view: str
    keys: dict[str, Any]
    purpose: str
    schema: SchemaInfo
    data: dict[str, Any]
    provenance: Provenance
    snapshot_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    freshness_ms: int | None = None
    warnings: list[str] = field(default_factory=list)

    def __getitem__(self, key: str) -> Any:
        """Access field values directly via indexing."""
        return self.data[key]

    def get(self, key: str, default: Any = None) -> Any:
        """Get a field value with a default."""
        return self.data.get(key, default)

    @property
    def field_names(self) -> list[str]:
        """List of field names in the data."""
        return list(self.data.keys())

    def field_metadata(self, field_name: str) -> FieldMetadata | None:
        """Get metadata for a specific field."""
        return self.schema.fields.get(field_name)

    def is_field_masked(self, field_name: str) -> bool:
        """Check if a specific field is masked."""
        meta = self.field_metadata(field_name)
        return meta is not None and meta.is_masked

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "view": self.view,
            "keys": self.keys,
            "purpose": self.purpose,
            "data": self.data,
            "snapshot_time": self.snapshot_time.isoformat(),
            "freshness_ms": self.freshness_ms,
            "warnings": self.warnings,
        }

    @classmethod
    def empty(
        cls,
        view: str,
        keys: dict[str, Any],
        purpose: str,
    ) -> ContextBundle:
        """
        Create an empty context bundle.

        Used for testing and as a placeholder when actual data
        is not available.
        """
        return cls(
            view=view,
            keys=keys,
            purpose=purpose,
            schema=SchemaInfo(view=view, version="0.0.0", fields={}),
            data={},
            provenance=Provenance(),
        )

