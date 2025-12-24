"""
pytest configuration and shared fixtures for reDB SDK tests.
"""

from datetime import datetime, timezone

import pytest

from redb.config import RedbConfig
from redb.context.bundle import (
    ContextBundle,
    FieldMetadata,
    MaskingType,
    Provenance,
    ProvenanceSource,
    SchemaInfo,
    SensitivityLevel,
)
from redb.identity.identity import AppIdentity, InstanceIdentity
from redb.streams.events import EventBundle, EventSource


@pytest.fixture
def sample_config() -> RedbConfig:
    """Sample configuration for tests."""
    return RedbConfig(
        mesh_url="redb://localhost:9090",
        tenant_id="test-tenant",
        app_id="test-app",
        app_name="Test Application",
        environment="test",
    )


@pytest.fixture
def sample_app_identity() -> AppIdentity:
    """Sample app identity for tests."""
    return AppIdentity(
        tenant_id="test-tenant",
        app_id="test-app",
        app_name="Test Application",
        environment="test",
        version="1.0.0",
    )


@pytest.fixture
def sample_instance_identity() -> InstanceIdentity:
    """Sample instance identity for tests."""
    return InstanceIdentity(
        instance_id="test-instance-123",
        agent_id="test-agent",
        agent_role="test-role",
        hostname="test-host",
    )


@pytest.fixture
def sample_schema() -> SchemaInfo:
    """Sample schema for tests."""
    return SchemaInfo(
        view="test_view_v1",
        version="1.0.0",
        fields={
            "id": FieldMetadata(
                name="id",
                data_type="string",
                sensitivity=SensitivityLevel.INTERNAL,
            ),
            "name": FieldMetadata(
                name="name",
                data_type="string",
                sensitivity=SensitivityLevel.INTERNAL,
            ),
            "email": FieldMetadata(
                name="email",
                data_type="string",
                sensitivity=SensitivityLevel.RESTRICTED,
                masking=MaskingType.REDACTED,
                masking_reason="Policy: test_policy",
                semantic_type="email",
            ),
        },
        description="Test view for unit tests",
    )


@pytest.fixture
def sample_provenance() -> Provenance:
    """Sample provenance for tests."""
    return Provenance(
        sources=[
            ProvenanceSource(
                system="test-system",
                dataset="test-dataset",
                timestamp=datetime.now(timezone.utc),
                version="v1",
            ),
        ],
        mesh_version="1.0.0",
        request_id="req-test-123",
        policies_applied=["test_policy_v1"],
    )


@pytest.fixture
def sample_context_bundle(sample_schema: SchemaInfo, sample_provenance: Provenance) -> ContextBundle:
    """Sample context bundle for tests."""
    return ContextBundle(
        view="test_view_v1",
        keys={"id": "test-123"},
        purpose="test_purpose",
        schema=sample_schema,
        data={
            "id": "test-123",
            "name": "Test Name",
            "email": "[REDACTED]",
        },
        provenance=sample_provenance,
        freshness_ms=100,
    )


@pytest.fixture
def sample_event_bundle() -> EventBundle:
    """Sample event bundle for tests."""
    return EventBundle(
        event_id="evt-test-123",
        event_type="test.event",
        payload={
            "key": "value",
            "number": 42,
        },
        source=EventSource(
            product="test-product",
            partition="test-partition",
            offset="100",
        ),
        correlation_id="corr-test-123",
    )

