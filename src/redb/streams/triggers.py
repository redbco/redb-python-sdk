"""
reDB triggers.

Triggers define conditions that cause events to be routed to agents.
Instead of manually polling or scheduling, agents declare what
conditions should trigger their work.

This is a placeholder implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class TriggerType(Enum):
    """Types of triggers."""

    EVENT = "event"  # Triggered by specific event types
    SCHEDULE = "schedule"  # Triggered on a schedule
    CONDITION = "condition"  # Triggered when condition is met
    MANUAL = "manual"  # Manually triggered


class ConditionOperator(Enum):
    """Operators for trigger conditions."""

    EQUALS = "eq"
    NOT_EQUALS = "ne"
    GREATER_THAN = "gt"
    LESS_THAN = "lt"
    CONTAINS = "contains"
    MATCHES = "matches"  # Regex match
    EXISTS = "exists"


@dataclass(frozen=True)
class TriggerCondition:
    """
    A condition that must be met for a trigger to fire.

    Conditions can check event fields against values.

    Attributes:
        field: Field path to check (e.g., "payload.order_type")
        operator: Comparison operator
        value: Value to compare against
    """

    field_path: str
    operator: ConditionOperator
    value: Any = None

    def evaluate(self, event: dict[str, Any]) -> bool:
        """
        Evaluate this condition against an event.

        Args:
            event: Event data to evaluate

        Returns:
            True if condition is met
        """
        # Navigate to field
        current = event
        for part in self.field_path.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                # Field doesn't exist
                return self.operator == ConditionOperator.EXISTS and self.value is False

        # Evaluate operator
        match self.operator:
            case ConditionOperator.EQUALS:
                return bool(current == self.value)
            case ConditionOperator.NOT_EQUALS:
                return bool(current != self.value)
            case ConditionOperator.GREATER_THAN:
                return bool(current > self.value)
            case ConditionOperator.LESS_THAN:
                return bool(current < self.value)
            case ConditionOperator.CONTAINS:
                return bool(self.value in current)
            case ConditionOperator.EXISTS:
                return bool(self.value)
            case ConditionOperator.MATCHES:
                import re

                return bool(re.match(str(self.value), str(current)))
            case _:
                return False

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "field": self.field_path,
            "operator": self.operator.value,
            "value": self.value,
        }


@dataclass
class Trigger:
    """
    A trigger definition for routing events to agents.

    Triggers define when events should be delivered to a pool.
    They can be based on event types, conditions, or schedules.

    Attributes:
        name: Trigger name
        trigger_type: Type of trigger
        pool: Target agent pool
        event_types: Event types to match (for EVENT triggers)
        conditions: Conditions to evaluate
        schedule: Cron expression (for SCHEDULE triggers)
        enabled: Whether the trigger is active

    Example:
        >>> trigger = Trigger(
        ...     name="high_value_orders",
        ...     trigger_type=TriggerType.EVENT,
        ...     pool="fraud.reviewers",
        ...     event_types=["order.created"],
        ...     conditions=[
        ...         TriggerCondition("payload.total", ConditionOperator.GREATER_THAN, 1000),
        ...     ],
        ... )
    """

    name: str
    trigger_type: TriggerType
    pool: str
    event_types: list[str] = field(default_factory=list)
    conditions: list[TriggerCondition] = field(default_factory=list)
    schedule: str | None = None
    enabled: bool = True

    def matches(self, event: dict[str, Any]) -> bool:
        """
        Check if this trigger matches an event.

        Args:
            event: Event to check

        Returns:
            True if trigger matches
        """
        if not self.enabled:
            return False

        # Check event type
        event_type = event.get("event_type", "")
        if self.event_types and event_type not in self.event_types:
            return False

        # Check conditions
        return all(condition.evaluate(event) for condition in self.conditions)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "trigger_type": self.trigger_type.value,
            "pool": self.pool,
            "event_types": self.event_types,
            "conditions": [c.to_dict() for c in self.conditions],
            "schedule": self.schedule,
            "enabled": self.enabled,
        }

