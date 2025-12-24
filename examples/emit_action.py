#!/usr/bin/env python3
"""
Emission example: Emitting facts and actions to the mesh.

This example demonstrates how agents emit decisions and observations
back to the mesh rather than mutating databases directly.

This runs without network calls using mocked emission.
"""

import uuid
from datetime import datetime, timezone
from typing import Any

from redb.emit.emitter import Emission, EmissionStatus, Emitter


class MockEmitter:
    """Mock emitter for demonstration."""
    
    def __init__(self) -> None:
        self._emissions: list[Emission] = []
        self._seen_keys: set[str] = set()
    
    def emit(
        self,
        product: str,
        event: dict[str, Any],
        *,
        idempotency_key: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Emission:
        """Emit an event (mocked)."""
        
        # Check idempotency
        if idempotency_key and idempotency_key in self._seen_keys:
            emission = Emission(
                emission_id=str(uuid.uuid4()),
                product=product,
                event=event,
                idempotency_key=idempotency_key,
                status=EmissionStatus.DUPLICATE,
            )
            self._emissions.append(emission)
            return emission
        
        if idempotency_key:
            self._seen_keys.add(idempotency_key)
        
        emission = Emission(
            emission_id=str(uuid.uuid4()),
            product=product,
            event=event,
            idempotency_key=idempotency_key,
            status=EmissionStatus.ACCEPTED,
        )
        self._emissions.append(emission)
        return emission
    
    @property
    def emissions(self) -> list[Emission]:
        return self._emissions


def demo_basic_emission(emitter: MockEmitter) -> None:
    """Demonstrate basic emission."""
    print("1. Basic Emission")
    print("-" * 40)
    
    # Emit a fraud decision
    emission = emitter.emit(
        product="orders.fraud_decisions",
        event={
            "order_id": "ORD-12345",
            "decision": "APPROVE",
            "risk_score": 0.15,
            "model_version": "fraud-v3.2.1",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    
    print(f"Emitted to: {emission.product}")
    print(f"Emission ID: {emission.emission_id}")
    print(f"Status: {emission.status.value}")
    print(f"Event: {emission.event}")
    print()


def demo_idempotent_emission(emitter: MockEmitter) -> None:
    """Demonstrate idempotent emission."""
    print("2. Idempotent Emission")
    print("-" * 40)
    
    task_id = "task-abc123"
    idempotency_key = f"decision-{task_id}"
    
    # First emission
    emission1 = emitter.emit(
        product="orders.fraud_decisions",
        event={
            "order_id": "ORD-12346",
            "decision": "FLAG",
            "risk_score": 0.72,
        },
        idempotency_key=idempotency_key,
    )
    
    print(f"First emission:")
    print(f"  Status: {emission1.status.value}")
    print(f"  Idempotency key: {emission1.idempotency_key}")
    
    # Retry with same idempotency key (e.g., after crash recovery)
    emission2 = emitter.emit(
        product="orders.fraud_decisions",
        event={
            "order_id": "ORD-12346",
            "decision": "FLAG",
            "risk_score": 0.72,
        },
        idempotency_key=idempotency_key,
    )
    
    print(f"Second emission (same key):")
    print(f"  Status: {emission2.status.value}")
    print(f"  Result: Duplicate detected, not re-emitted")
    print()


def demo_structured_facts(emitter: MockEmitter) -> None:
    """Demonstrate emitting structured facts."""
    print("3. Structured Facts")
    print("-" * 40)
    
    # Emit a complex decision with full context
    emission = emitter.emit(
        product="orders.fraud_decisions",
        event={
            # Decision
            "order_id": "ORD-12347",
            "decision": "REVIEW",
            "risk_score": 0.55,
            
            # Risk factors (for explainability)
            "risk_factors": [
                {"factor": "high_value", "contribution": 0.2},
                {"factor": "new_customer", "contribution": 0.15},
                {"factor": "velocity", "contribution": 0.1},
                {"factor": "geography", "contribution": 0.1},
            ],
            
            # Model information (for governance)
            "model": {
                "name": "fraud-detection",
                "version": "3.2.1",
                "trained_at": "2024-01-10T00:00:00Z",
            },
            
            # Audit context
            "context_request_id": "req-xyz789",
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
        },
        idempotency_key="decision-task-xyz789",
    )
    
    print(f"Emitted structured fact:")
    print(f"  Product: {emission.product}")
    print(f"  Decision: {emission.event['decision']}")
    print(f"  Risk factors: {len(emission.event['risk_factors'])} factors")
    print(f"  Model: {emission.event['model']['name']} v{emission.event['model']['version']}")
    print()


def demo_multiple_products(emitter: MockEmitter) -> None:
    """Demonstrate emitting to multiple products."""
    print("4. Multiple Products")
    print("-" * 40)
    
    order_id = "ORD-12348"
    
    # Emit main decision
    decision_emission = emitter.emit(
        product="orders.fraud_decisions",
        event={
            "order_id": order_id,
            "decision": "APPROVE",
            "risk_score": 0.08,
        },
        idempotency_key=f"decision-{order_id}",
    )
    print(f"Decision emission: {decision_emission.status.value}")
    
    # Emit metric for monitoring
    metric_emission = emitter.emit(
        product="metrics.fraud_scores",
        event={
            "order_id": order_id,
            "score": 0.08,
            "percentile": 15,  # 15th percentile (low risk)
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )
    print(f"Metric emission: {metric_emission.status.value}")
    
    # Emit for real-time dashboard
    dashboard_emission = emitter.emit(
        product="dashboards.fraud_activity",
        event={
            "type": "decision",
            "order_id": order_id,
            "decision": "APPROVE",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )
    print(f"Dashboard emission: {dashboard_emission.status.value}")
    print()


def main() -> None:
    """Demonstrate emission patterns."""
    
    print("=" * 60)
    print("reDB SDK - Emission Example")
    print("=" * 60)
    print()
    
    # In production:
    # client = RedbClient.connect(mesh_url="redb://localhost:9090")
    # client.emit(product="...", event={...})
    
    # For this example, we use a mock emitter
    print("Using mock emitter for demonstration")
    print()
    
    emitter = MockEmitter()
    
    # Run demonstrations
    demo_basic_emission(emitter)
    demo_idempotent_emission(emitter)
    demo_structured_facts(emitter)
    demo_multiple_products(emitter)
    
    # Summary
    print("=" * 60)
    print("Summary")
    print("-" * 40)
    
    print(f"Total emissions: {len(emitter.emissions)}")
    
    accepted = len([e for e in emitter.emissions if e.status == EmissionStatus.ACCEPTED])
    duplicate = len([e for e in emitter.emissions if e.status == EmissionStatus.DUPLICATE])
    
    print(f"  Accepted: {accepted}")
    print(f"  Duplicate (idempotent): {duplicate}")
    print()
    
    products = set(e.product for e in emitter.emissions)
    print(f"Products used: {len(products)}")
    for product in sorted(products):
        count = len([e for e in emitter.emissions if e.product == product])
        print(f"  {product}: {count} emissions")
    print()
    
    print("Key takeaways:")
    print("  - Agents emit facts, not database mutations")
    print("  - Idempotency keys prevent duplicate processing")
    print("  - Structured facts enable explainability")
    print("  - Multiple products for different consumers")
    print("  - Full audit trail maintained by mesh")


if __name__ == "__main__":
    main()

