"""
reDB streams module.

Streams enable event-driven agent patterns. Instead of polling or
manual scheduling, agents subscribe to streams and react to events.

The mesh manages:
    - Event routing and delivery
    - Load balancing across agent instances
    - Retries and failure recovery
    - Exactly-once semantics

This module provides:
    - StreamSubscription: Subscribe to event streams
    - EventBundle: Events delivered to agents
    - AgentTask: Individual tasks for processing
    - Triggers: Patterns for event-driven work

This is NOT a message queue client. The mesh abstracts away
the underlying event infrastructure.
"""

from redb.streams.events import EventBundle
from redb.streams.subscription import AgentTask, StreamSubscription
from redb.streams.triggers import Trigger, TriggerCondition

__all__ = [
    "AgentTask",
    "EventBundle",
    "StreamSubscription",
    "Trigger",
    "TriggerCondition",
]

