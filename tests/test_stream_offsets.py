"""
Tests for the streams module.
"""

from datetime import datetime, timezone

from redb.streams.events import EventBundle, EventSource
from redb.streams.subscription import MockSubscription
from redb.streams.triggers import (
    ConditionOperator,
    Trigger,
    TriggerCondition,
    TriggerType,
)


class TestEventBundle:
    """Tests for EventBundle."""

    def test_create_event_bundle(self) -> None:
        """Test creating an EventBundle."""
        event = EventBundle(
            event_id="evt-123",
            event_type="order.created",
            payload={"order_id": "ORD-123", "total": 99.99},
            source=EventSource(product="orders"),
        )

        assert event.event_id == "evt-123"
        assert event.event_type == "order.created"
        assert event.payload == {"order_id": "ORD-123", "total": 99.99}

    def test_event_payload_access(self) -> None:
        """Test accessing event payload."""
        event = EventBundle(
            event_id="evt-123",
            event_type="test",
            payload={"key": "value", "number": 42},
            source=EventSource(product="test"),
        )

        # Direct access
        assert event["key"] == "value"
        assert event["number"] == 42

        # With get
        assert event.get("key") == "value"
        assert event.get("missing", "default") == "default"

    def test_event_age(self) -> None:
        """Test event age calculation."""
        # Event produced 1 second ago
        event = EventBundle(
            event_id="evt-123",
            event_type="test",
            payload={},
            source=EventSource(product="test"),
            produced_at=datetime.now(timezone.utc),
        )

        # Age should be very small (< 1000ms typically)
        assert event.age_ms >= 0
        assert event.age_ms < 1000

    def test_to_dict(self) -> None:
        """Test converting event to dict."""
        event = EventBundle(
            event_id="evt-123",
            event_type="test",
            payload={"key": "value"},
            source=EventSource(product="test", partition="p1"),
            correlation_id="corr-123",
        )

        result = event.to_dict()

        assert result["event_id"] == "evt-123"
        assert result["event_type"] == "test"
        assert result["payload"] == {"key": "value"}
        assert result["correlation_id"] == "corr-123"
        assert result["source"]["product"] == "test"

    def test_from_dict(self) -> None:
        """Test creating event from dict."""
        data = {
            "event_id": "evt-123",
            "event_type": "test",
            "payload": {"key": "value"},
            "source": {"product": "test"},
            "produced_at": "2024-01-15T10:30:00+00:00",
        }

        event = EventBundle.from_dict(data)

        assert event.event_id == "evt-123"
        assert event.event_type == "test"
        assert event.payload == {"key": "value"}


class TestMockSubscription:
    """Tests for MockSubscription."""

    def test_iterate_events(self) -> None:
        """Test iterating over mock events."""
        events = [
            {"event_id": "1", "event_type": "test", "payload": {"n": 1}},
            {"event_id": "2", "event_type": "test", "payload": {"n": 2}},
            {"event_id": "3", "event_type": "test", "payload": {"n": 3}},
        ]

        subscription = MockSubscription(events=events, purpose="test")

        tasks = list(subscription)

        assert len(tasks) == 3
        assert tasks[0].event.event_id == "1"
        assert tasks[1].event.event_id == "2"
        assert tasks[2].event.event_id == "3"

    def test_task_has_event(self) -> None:
        """Test that tasks have events."""
        events = [{"event_id": "1", "event_type": "test", "payload": {"key": "value"}}]
        subscription = MockSubscription(events=events, purpose="test")

        task = next(iter(subscription))

        assert task.event is not None
        assert task.event.event_id == "1"
        assert task.event.payload["key"] == "value"

    def test_task_has_id(self) -> None:
        """Test that tasks have IDs."""
        events = [{"event_id": "evt-1"}]
        subscription = MockSubscription(events=events, purpose="test")

        task = next(iter(subscription))

        assert task.id is not None
        assert "evt-1" in task.id

    def test_task_ack(self) -> None:
        """Test acknowledging a task."""
        events = [{"event_id": "1"}]
        subscription = MockSubscription(events=events, purpose="test")

        task = next(iter(subscription))

        # Should not raise
        task.ack()

        # Task should be removed from inflight
        assert subscription.inflight_count == 0

    def test_task_reject(self) -> None:
        """Test rejecting a task."""
        events = [{"event_id": "1"}]
        subscription = MockSubscription(events=events, purpose="test")

        task = next(iter(subscription))

        # Should not raise
        task.reject(reason="test failure", retry=True)

        # Task should be removed from inflight
        assert subscription.inflight_count == 0

    def test_empty_subscription(self) -> None:
        """Test iterating over empty subscription."""
        subscription = MockSubscription(events=[], purpose="test")

        tasks = list(subscription)

        assert len(tasks) == 0


class TestTriggerCondition:
    """Tests for TriggerCondition."""

    def test_equals_condition(self) -> None:
        """Test equals condition."""
        condition = TriggerCondition(
            field_path="payload.status",
            operator=ConditionOperator.EQUALS,
            value="active",
        )

        assert condition.evaluate({"payload": {"status": "active"}}) is True
        assert condition.evaluate({"payload": {"status": "inactive"}}) is False

    def test_greater_than_condition(self) -> None:
        """Test greater than condition."""
        condition = TriggerCondition(
            field_path="payload.amount",
            operator=ConditionOperator.GREATER_THAN,
            value=100,
        )

        assert condition.evaluate({"payload": {"amount": 150}}) is True
        assert condition.evaluate({"payload": {"amount": 50}}) is False

    def test_contains_condition(self) -> None:
        """Test contains condition."""
        condition = TriggerCondition(
            field_path="payload.tags",
            operator=ConditionOperator.CONTAINS,
            value="urgent",
        )

        assert condition.evaluate({"payload": {"tags": ["urgent", "support"]}}) is True
        assert condition.evaluate({"payload": {"tags": ["normal"]}}) is False

    def test_nested_field_path(self) -> None:
        """Test nested field path."""
        condition = TriggerCondition(
            field_path="payload.customer.tier",
            operator=ConditionOperator.EQUALS,
            value="premium",
        )

        event = {"payload": {"customer": {"tier": "premium"}}}
        assert condition.evaluate(event) is True

    def test_missing_field(self) -> None:
        """Test condition with missing field."""
        condition = TriggerCondition(
            field_path="payload.missing",
            operator=ConditionOperator.EQUALS,
            value="test",
        )

        assert condition.evaluate({"payload": {}}) is False


class TestTrigger:
    """Tests for Trigger."""

    def test_create_trigger(self) -> None:
        """Test creating a Trigger."""
        trigger = Trigger(
            name="high_value_orders",
            trigger_type=TriggerType.EVENT,
            pool="fraud.reviewers",
            event_types=["order.created"],
        )

        assert trigger.name == "high_value_orders"
        assert trigger.pool == "fraud.reviewers"
        assert trigger.event_types == ["order.created"]

    def test_trigger_matches_event_type(self) -> None:
        """Test trigger matching by event type."""
        trigger = Trigger(
            name="test",
            trigger_type=TriggerType.EVENT,
            pool="test.pool",
            event_types=["order.created"],
        )

        assert trigger.matches({"event_type": "order.created"}) is True
        assert trigger.matches({"event_type": "order.deleted"}) is False

    def test_trigger_matches_with_conditions(self) -> None:
        """Test trigger matching with conditions."""
        trigger = Trigger(
            name="test",
            trigger_type=TriggerType.EVENT,
            pool="test.pool",
            event_types=["order.created"],
            conditions=[
                TriggerCondition(
                    field_path="payload.total",
                    operator=ConditionOperator.GREATER_THAN,
                    value=1000,
                ),
            ],
        )

        # Matches event type and condition
        assert trigger.matches({
            "event_type": "order.created",
            "payload": {"total": 1500},
        }) is True

        # Matches event type but not condition
        assert trigger.matches({
            "event_type": "order.created",
            "payload": {"total": 500},
        }) is False

    def test_disabled_trigger(self) -> None:
        """Test disabled trigger doesn't match."""
        trigger = Trigger(
            name="test",
            trigger_type=TriggerType.EVENT,
            pool="test.pool",
            event_types=["order.created"],
            enabled=False,
        )

        assert trigger.matches({"event_type": "order.created"}) is False

