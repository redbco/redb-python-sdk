"""
Tests for the context module.
"""

from datetime import datetime

import pytest

from redb.context.bundle import (
    ContextBundle,
    FieldMetadata,
    MaskingType,
    SensitivityLevel,
)
from redb.context.request import ContextRequest


class TestContextRequest:
    """Tests for ContextRequest."""

    def test_create_request(self) -> None:
        """Test creating a ContextRequest."""
        request = ContextRequest(
            view="support_case_v3",
            keys={"case_id": "C-123"},
            purpose="support_assist",
        )

        assert request.view == "support_case_v3"
        assert request.keys == {"case_id": "C-123"}
        assert request.purpose == "support_assist"

    def test_request_defaults(self) -> None:
        """Test ContextRequest default values."""
        request = ContextRequest(
            view="test",
            keys={"id": "1"},
            purpose="test",
        )

        assert request.as_of is None
        assert request.freshness_ms is None
        assert request.include_provenance is True
        assert request.correlation_id is None
        assert request.metadata == {}

    def test_request_with_time_constraints(self) -> None:
        """Test ContextRequest with time constraints."""
        as_of = datetime(2024, 1, 15, 12, 0, 0)

        request = ContextRequest(
            view="test",
            keys={"id": "1"},
            purpose="test",
            as_of=as_of,
            freshness_ms=5000,
        )

        assert request.as_of == as_of
        assert request.freshness_ms == 5000

    def test_request_validation_empty_view(self) -> None:
        """Test that empty view raises error."""
        with pytest.raises(ValueError, match="view is required"):
            ContextRequest(
                view="",
                keys={"id": "1"},
                purpose="test",
            )

    def test_request_validation_empty_keys(self) -> None:
        """Test that empty keys raises error."""
        with pytest.raises(ValueError, match="keys are required"):
            ContextRequest(
                view="test",
                keys={},
                purpose="test",
            )

    def test_request_validation_empty_purpose(self) -> None:
        """Test that empty purpose raises error."""
        with pytest.raises(ValueError, match="purpose is required"):
            ContextRequest(
                view="test",
                keys={"id": "1"},
                purpose="",
            )

    def test_with_purpose(self) -> None:
        """Test creating request with different purpose."""
        request = ContextRequest(
            view="test",
            keys={"id": "1"},
            purpose="original",
        )

        new_request = request.with_purpose("new_purpose")

        assert new_request.purpose == "new_purpose"
        assert new_request.view == request.view
        assert new_request.keys == request.keys
        # Original unchanged
        assert request.purpose == "original"

    def test_with_keys(self) -> None:
        """Test creating request with additional keys."""
        request = ContextRequest(
            view="test",
            keys={"id": "1"},
            purpose="test",
        )

        new_request = request.with_keys(extra_key="value")

        assert new_request.keys == {"id": "1", "extra_key": "value"}
        # Original unchanged
        assert request.keys == {"id": "1"}

    def test_to_dict(self) -> None:
        """Test converting request to dict."""
        request = ContextRequest(
            view="test",
            keys={"id": "1"},
            purpose="test",
        )

        result = request.to_dict()

        assert result["view"] == "test"
        assert result["keys"] == {"id": "1"}
        assert result["purpose"] == "test"


class TestFieldMetadata:
    """Tests for FieldMetadata."""

    def test_create_field_metadata(self) -> None:
        """Test creating FieldMetadata."""
        field = FieldMetadata(
            name="email",
            data_type="string",
            sensitivity=SensitivityLevel.RESTRICTED,
            semantic_type="email",
        )

        assert field.name == "email"
        assert field.data_type == "string"
        assert field.sensitivity == SensitivityLevel.RESTRICTED
        assert field.semantic_type == "email"

    def test_is_masked(self) -> None:
        """Test is_masked property."""
        unmasked = FieldMetadata(
            name="test",
            data_type="string",
            masking=MaskingType.NONE,
        )

        masked = FieldMetadata(
            name="test",
            data_type="string",
            masking=MaskingType.REDACTED,
        )

        assert unmasked.is_masked is False
        assert masked.is_masked is True

    def test_is_sensitive(self) -> None:
        """Test is_sensitive property."""
        internal = FieldMetadata(
            name="test",
            data_type="string",
            sensitivity=SensitivityLevel.INTERNAL,
        )

        restricted = FieldMetadata(
            name="test",
            data_type="string",
            sensitivity=SensitivityLevel.RESTRICTED,
        )

        privileged = FieldMetadata(
            name="test",
            data_type="string",
            sensitivity=SensitivityLevel.PRIVILEGED,
        )

        assert internal.is_sensitive is False
        assert restricted.is_sensitive is True
        assert privileged.is_sensitive is True


class TestContextBundle:
    """Tests for ContextBundle."""

    def test_create_bundle(self, sample_context_bundle: ContextBundle) -> None:
        """Test creating a ContextBundle."""
        assert sample_context_bundle.view == "test_view_v1"
        assert sample_context_bundle.keys == {"id": "test-123"}
        assert sample_context_bundle.purpose == "test_purpose"

    def test_data_access(self, sample_context_bundle: ContextBundle) -> None:
        """Test accessing data in bundle."""
        # Direct access
        assert sample_context_bundle["id"] == "test-123"
        assert sample_context_bundle["name"] == "Test Name"

        # With get
        assert sample_context_bundle.get("id") == "test-123"
        assert sample_context_bundle.get("missing", "default") == "default"

    def test_field_names(self, sample_context_bundle: ContextBundle) -> None:
        """Test field_names property."""
        names = sample_context_bundle.field_names

        assert "id" in names
        assert "name" in names
        assert "email" in names

    def test_field_metadata(self, sample_context_bundle: ContextBundle) -> None:
        """Test getting field metadata."""
        meta = sample_context_bundle.field_metadata("email")

        assert meta is not None
        assert meta.name == "email"
        assert meta.is_masked is True

    def test_is_field_masked(self, sample_context_bundle: ContextBundle) -> None:
        """Test is_field_masked method."""
        assert sample_context_bundle.is_field_masked("email") is True
        assert sample_context_bundle.is_field_masked("name") is False

    def test_schema_masked_fields(self, sample_context_bundle: ContextBundle) -> None:
        """Test schema.masked_fields property."""
        masked = sample_context_bundle.schema.masked_fields

        assert "email" in masked
        assert "name" not in masked
        assert "id" not in masked

    def test_schema_sensitive_fields(self, sample_context_bundle: ContextBundle) -> None:
        """Test schema.sensitive_fields property."""
        sensitive = sample_context_bundle.schema.sensitive_fields

        assert "email" in sensitive

    def test_to_dict(self, sample_context_bundle: ContextBundle) -> None:
        """Test converting bundle to dict."""
        result = sample_context_bundle.to_dict()

        assert result["view"] == "test_view_v1"
        assert result["keys"] == {"id": "test-123"}
        assert result["purpose"] == "test_purpose"
        assert result["data"] == sample_context_bundle.data

    def test_empty_bundle(self) -> None:
        """Test creating empty bundle."""
        bundle = ContextBundle.empty(
            view="test",
            keys={"id": "1"},
            purpose="test",
        )

        assert bundle.view == "test"
        assert bundle.data == {}
        assert bundle.schema.fields == {}

