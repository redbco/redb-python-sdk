#!/usr/bin/env python3
"""
Stream-based agent example: Processing events from the mesh.

This example demonstrates the event-driven agent pattern:
subscribing to a pool and processing tasks.

This runs without network calls using mocked events.
"""

from datetime import datetime, timezone
from typing import Any

from redb.streams.subscription import MockSubscription
from redb.context.bundle import (
    ContextBundle,
    FieldMetadata,
    Provenance,
    SchemaInfo,
    SensitivityLevel,
)


def create_mock_events() -> list[dict[str, Any]]:
    """Create mock events for demonstration."""
    return [
        {
            "event_id": "evt-001",
            "event_type": "order.created",
            "payload": {
                "order_id": "ORD-12345",
                "customer_id": "CUST-100",
                "total": 299.99,
                "items_count": 3,
            },
            "context_hints": {
                "order_id": "ORD-12345",
            },
        },
        {
            "event_id": "evt-002",
            "event_type": "order.created",
            "payload": {
                "order_id": "ORD-12346",
                "customer_id": "CUST-200",
                "total": 1599.00,
                "items_count": 1,
            },
            "context_hints": {
                "order_id": "ORD-12346",
            },
        },
        {
            "event_id": "evt-003",
            "event_type": "order.created",
            "payload": {
                "order_id": "ORD-12347",
                "customer_id": "CUST-100",
                "total": 49.99,
                "items_count": 1,
            },
            "context_hints": {
                "order_id": "ORD-12347",
            },
        },
    ]


def create_mock_context(order_id: str, total: float) -> ContextBundle:
    """Create mock fraud signals context."""
    # Simulate different risk profiles based on amount
    is_high_value = total > 1000
    
    schema = SchemaInfo(
        view="fraud_signals_v3",
        version="3.0.0",
        fields={
            "order_id": FieldMetadata(name="order_id", data_type="string"),
            "order_amount": FieldMetadata(name="order_amount", data_type="decimal"),
            "customer_age_days": FieldMetadata(name="customer_age_days", data_type="integer"),
            "customer_avg_order": FieldMetadata(name="customer_avg_order", data_type="decimal"),
            "orders_last_24h": FieldMetadata(name="orders_last_24h", data_type="integer"),
            "previous_fraud_flags": FieldMetadata(
                name="previous_fraud_flags", 
                data_type="integer",
                sensitivity=SensitivityLevel.CONFIDENTIAL,
            ),
        },
    )
    
    return ContextBundle(
        view="fraud_signals_v3",
        keys={"order_id": order_id},
        purpose="fraud_scoring",
        schema=schema,
        data={
            "order_id": order_id,
            "order_amount": total,
            "customer_age_days": 45 if not is_high_value else 5,
            "customer_avg_order": 150.0,
            "orders_last_24h": 1 if not is_high_value else 8,
            "previous_fraud_flags": 0 if not is_high_value else 1,
        },
        provenance=Provenance(
            request_id=f"req-{order_id}",
            policies_applied=["fraud_access_v1"],
        ),
    )


def calculate_risk_score(ctx: ContextBundle) -> float:
    """Simple risk scoring."""
    score = 0.0
    
    # High value order
    amount = ctx.get("order_amount", 0)
    if amount > 1000:
        score += 0.3
    elif amount > 500:
        score += 0.1
    
    # New customer
    age = ctx.get("customer_age_days", 0)
    if age < 7:
        score += 0.3
    elif age < 30:
        score += 0.1
    
    # Velocity
    recent = ctx.get("orders_last_24h", 0)
    if recent > 5:
        score += 0.2
    
    # Previous flags
    flags = ctx.get("previous_fraud_flags", 0)
    score += flags * 0.15
    
    return min(1.0, score)


def make_decision(score: float) -> dict[str, Any]:
    """Make approval decision."""
    if score < 0.3:
        return {"decision": "APPROVE", "reason": "Low risk"}
    elif score < 0.6:
        return {"decision": "REVIEW", "reason": "Medium risk - needs review"}
    else:
        return {"decision": "FLAG", "reason": "High risk"}


def main() -> None:
    """Demonstrate event-driven agent pattern."""
    
    print("=" * 60)
    print("reDB SDK - Stream-Based Agent Example")
    print("=" * 60)
    print()
    
    # In production:
    # client = RedbClient.connect(mesh_url="redb://localhost:9090")
    # for task in client.agent(pool="fraud.orders", purpose="fraud_scoring"):
    #     ...
    
    # For this example, we use a mock subscription
    print("Creating mock subscription with 3 events...")
    events = create_mock_events()
    subscription = MockSubscription(
        events=events,
        pool="fraud.orders",
        purpose="fraud_scoring"
    )
    print()
    
    # Track emitted decisions (would go to mesh in production)
    emitted_decisions: list[dict[str, Any]] = []
    
    print("Processing events from pool: fraud.orders")
    print("Purpose: fraud_scoring")
    print("-" * 40)
    print()
    
    for task in subscription:
        event = task.event
        order_id = event.payload.get("order_id", "unknown")
        total = event.payload.get("total", 0)
        
        print(f"Task: {task.id}")
        print(f"  Event ID: {event.event_id}")
        print(f"  Event Type: {event.event_type}")
        print(f"  Order ID: {order_id}")
        print(f"  Total: ${total:.2f}")
        print(f"  Attempt: {task.attempt}")
        
        # In production, task.context() would fetch from mesh
        # Here we create mock context
        ctx = create_mock_context(order_id, total)
        
        print(f"  Context fetched:")
        print(f"    Customer age: {ctx.get('customer_age_days')} days")
        print(f"    Orders (24h): {ctx.get('orders_last_24h')}")
        print(f"    Previous flags: {ctx.get('previous_fraud_flags')}")
        
        # Calculate risk
        risk_score = calculate_risk_score(ctx)
        print(f"  Risk score: {risk_score:.2f}")
        
        # Make decision
        decision = make_decision(risk_score)
        print(f"  Decision: {decision['decision']} - {decision['reason']}")
        
        # Emit decision (would go to mesh in production)
        emission = {
            "order_id": order_id,
            "risk_score": risk_score,
            **decision,
            "idempotency_key": f"decision-{task.id}",
            "context_request_id": ctx.provenance.request_id,
        }
        emitted_decisions.append(emission)
        print(f"  Emitted decision with idempotency_key: decision-{task.id}")
        
        # Acknowledge
        task.ack()
        print(f"  Task acknowledged")
        print()
    
    # Summary
    print("=" * 60)
    print("Processing complete!")
    print("-" * 40)
    print(f"Events processed: {len(emitted_decisions)}")
    
    approve_count = len([d for d in emitted_decisions if d["decision"] == "APPROVE"])
    review_count = len([d for d in emitted_decisions if d["decision"] == "REVIEW"])
    flag_count = len([d for d in emitted_decisions if d["decision"] == "FLAG"])
    
    print(f"Decisions: {approve_count} APPROVE, {review_count} REVIEW, {flag_count} FLAG")
    print()
    print("Key takeaways:")
    print("  - Agent subscribes to a pool, receives tasks")
    print("  - Each task has an event with payload")
    print("  - Agent fetches context for each task")
    print("  - Decisions are emitted with idempotency keys")
    print("  - Tasks must be acknowledged")


if __name__ == "__main__":
    main()

