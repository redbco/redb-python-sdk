"""
reDB product schema.

Defines schema structures for Data Products.
Schemas describe the shape of data in products,
including field types, constraints, and metadata.

This is a placeholder implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SchemaField:
    """
    A field in a product schema.

    Describes a single field including its type, constraints,
    and metadata.

    Attributes:
        name: Field name
        data_type: Logical data type
        description: Human-readable description
        required: Whether the field is required
        default: Default value if not provided
        constraints: Additional constraints (min, max, pattern, etc.)
        sensitivity: Sensitivity classification
    """

    name: str
    data_type: str
    description: str | None = None
    required: bool = False
    default: Any = None
    constraints: dict[str, Any] = field(default_factory=dict)
    sensitivity: str = "internal"


@dataclass(frozen=True)
class ProductSchema:
    """
    Schema definition for a Data Product.

    Describes the shape of data in the product, including
    fields, types, and constraints.

    Attributes:
        name: Schema name
        version: Schema version
        fields: List of field definitions
        description: Human-readable description
        key_fields: Fields that form the primary key
    """

    name: str
    version: str
    fields: list[SchemaField] = field(default_factory=list)
    description: str | None = None
    key_fields: list[str] = field(default_factory=list)

    @property
    def field_names(self) -> list[str]:
        """List of all field names."""
        return [f.name for f in self.fields]

    @property
    def required_fields(self) -> list[str]:
        """List of required field names."""
        return [f.name for f in self.fields if f.required]

    def get_field(self, name: str) -> SchemaField | None:
        """Get a field by name."""
        for f in self.fields:
            if f.name == name:
                return f
        return None

    def validate(self, data: dict[str, Any]) -> list[str]:
        """
        Validate data against this schema.

        Args:
            data: Data to validate

        Returns:
            List of validation errors (empty if valid)
        """
        errors: list[str] = []

        # Check required fields
        for f in self.fields:
            if f.required and f.name not in data:
                errors.append(f"Missing required field: {f.name}")

        # Check for unknown fields
        known_fields = {f.name for f in self.fields}
        for key in data:
            if key not in known_fields:
                errors.append(f"Unknown field: {key}")

        return errors

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "key_fields": self.key_fields,
            "fields": [
                {
                    "name": f.name,
                    "data_type": f.data_type,
                    "description": f.description,
                    "required": f.required,
                    "default": f.default,
                    "constraints": f.constraints,
                    "sensitivity": f.sensitivity,
                }
                for f in self.fields
            ],
        }

