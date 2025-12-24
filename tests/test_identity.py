"""
Tests for the identity module.
"""

from datetime import datetime, timezone

import pytest

from redb.config import RedbConfig
from redb.identity.identity import AppIdentity, InstanceIdentity


class TestAppIdentity:
    """Tests for AppIdentity."""

    def test_create_app_identity(self) -> None:
        """Test creating an AppIdentity."""
        app = AppIdentity(
            tenant_id="acme",
            app_id="fraud-detector",
            app_name="Fraud Detector",
            environment="production",
            version="1.0.0",
        )

        assert app.tenant_id == "acme"
        assert app.app_id == "fraud-detector"
        assert app.app_name == "Fraud Detector"
        assert app.environment == "production"
        assert app.version == "1.0.0"

    def test_app_identity_defaults(self) -> None:
        """Test AppIdentity default values."""
        app = AppIdentity()

        assert app.tenant_id is None
        assert app.app_id is None
        assert app.app_name is None
        assert app.environment == "development"
        assert app.version is None
        assert app.build_metadata == {}

    def test_from_config(self, sample_config: RedbConfig) -> None:
        """Test creating AppIdentity from config."""
        app = AppIdentity.from_config(sample_config)

        assert app.tenant_id == sample_config.tenant_id
        assert app.app_id == sample_config.app_id
        assert app.app_name == sample_config.app_name
        assert app.environment == sample_config.environment

    def test_to_dict(self) -> None:
        """Test converting AppIdentity to dict."""
        app = AppIdentity(
            tenant_id="acme",
            app_id="test",
            environment="test",
        )

        result = app.to_dict()

        assert result["tenant_id"] == "acme"
        assert result["app_id"] == "test"
        assert result["environment"] == "test"

    def test_app_identity_is_immutable(self) -> None:
        """Test that AppIdentity is immutable (frozen dataclass)."""
        app = AppIdentity(app_id="test")

        with pytest.raises(AttributeError):
            app.app_id = "changed"  # type: ignore


class TestInstanceIdentity:
    """Tests for InstanceIdentity."""

    def test_create_instance_identity(self) -> None:
        """Test creating an InstanceIdentity."""
        instance = InstanceIdentity(
            instance_id="inst-123",
            agent_id="agent-1",
            agent_role="fraud_review",
            hostname="worker-1",
        )

        assert instance.instance_id == "inst-123"
        assert instance.agent_id == "agent-1"
        assert instance.agent_role == "fraud_review"
        assert instance.hostname == "worker-1"

    def test_generate_instance_identity(self) -> None:
        """Test generating a new InstanceIdentity."""
        instance = InstanceIdentity.generate()

        # Should have a UUID
        assert instance.instance_id is not None
        assert len(instance.instance_id) == 36  # UUID format

        # Should have a start time
        assert instance.started_at is not None
        assert instance.started_at <= datetime.now(timezone.utc)

    def test_generate_with_agent_info(self) -> None:
        """Test generating InstanceIdentity with agent info."""
        instance = InstanceIdentity.generate(
            agent_id="worker-1",
            agent_role="fraud_review",
        )

        assert instance.agent_id == "worker-1"
        assert instance.agent_role == "fraud_review"

    def test_two_generates_are_different(self) -> None:
        """Test that two generated identities are different."""
        instance1 = InstanceIdentity.generate()
        instance2 = InstanceIdentity.generate()

        assert instance1.instance_id != instance2.instance_id

    def test_with_agent(self) -> None:
        """Test creating a new identity with agent info."""
        instance = InstanceIdentity.generate()

        agent_instance = instance.with_agent("agent-1", role="reviewer")

        # Same instance ID
        assert agent_instance.instance_id == instance.instance_id
        # But with agent info
        assert agent_instance.agent_id == "agent-1"
        assert agent_instance.agent_role == "reviewer"

    def test_to_dict(self) -> None:
        """Test converting InstanceIdentity to dict."""
        instance = InstanceIdentity(
            instance_id="inst-123",
            agent_id="agent-1",
        )

        result = instance.to_dict()

        assert result["instance_id"] == "inst-123"
        assert result["agent_id"] == "agent-1"
        assert "started_at" in result

    def test_instance_identity_is_immutable(self) -> None:
        """Test that InstanceIdentity is immutable."""
        instance = InstanceIdentity(instance_id="test")

        with pytest.raises(AttributeError):
            instance.instance_id = "changed"  # type: ignore

