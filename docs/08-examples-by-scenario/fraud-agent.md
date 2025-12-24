# Fraud Detection Agent Example

This example shows how to build a fraud detection agent that evaluates orders in real-time using the reDB SDK.

## Scenario

A fraud agent that:
1. Receives order events from the mesh
2. Fetches fraud signals and customer history
3. Evaluates risk using ML model
4. Emits approval/flag decisions
5. Maintains full audit trail

## Why NOT an ORM

An ORM approach would:
```python
# ORM Pattern (NOT reDB)
order = Order.query.get(order_id)
customer = order.customer
transactions = customer.transactions.filter(days=90)
fraud_flags = FraudFlag.query.filter(customer_id=customer.id)
order.fraud_score = model.predict(...)
order.save()
```

Problems:
- No governance on transaction history access
- Sensitive financial data exposed
- No provenance for audit
- Model input not tracked

reDB approach:
```python
# reDB Pattern
ctx = client.context.fetch(
    view="fraud_signals_v3",
    keys={"order_id": order_id},
    purpose="fraud_scoring"
)
# Pre-aggregated signals, governed access, full lineage
```

## Complete Example

```python
#!/usr/bin/env python3
"""
Fraud Detection Agent using reDB SDK.

Evaluates orders for fraud risk using governed context
and emits decisions with full audit trail.
"""

import random
from redb import RedbClient


def calculate_risk_score(ctx) -> float:
    """
    Calculate fraud risk score from context.
    
    In production, this would use an ML model.
    """
    score = 0.0
    
    # Factor: Order amount vs customer average
    order_amount = ctx.get("order_amount", 0)
    avg_order = ctx.get("customer_avg_order", order_amount)
    if order_amount > avg_order * 3:
        score += 0.3
    
    # Factor: New customer
    customer_age_days = ctx.get("customer_age_days", 0)
    if customer_age_days < 30:
        score += 0.2
    
    # Factor: Shipping/billing mismatch
    if ctx.get("shipping_billing_mismatch", False):
        score += 0.25
    
    # Factor: Previous fraud flags
    fraud_flag_count = ctx.get("previous_fraud_flags", 0)
    if fraud_flag_count > 0:
        score += min(0.3, fraud_flag_count * 0.1)
    
    # Factor: High-risk geography
    if ctx.get("high_risk_geography", False):
        score += 0.15
    
    # Factor: Velocity (many orders recently)
    recent_order_count = ctx.get("orders_last_24h", 0)
    if recent_order_count > 5:
        score += 0.2
    
    return min(1.0, score)


def make_decision(risk_score: float, ctx) -> dict:
    """Make approval decision based on risk score."""
    order_amount = ctx.get("order_amount", 0)
    
    # Auto-approve low risk, small orders
    if risk_score < 0.3 and order_amount < 500:
        return {
            "decision": "APPROVE",
            "reason": "Low risk, small order",
            "requires_review": False,
        }
    
    # Auto-approve medium risk with good history
    customer_orders = ctx.get("total_customer_orders", 0)
    if risk_score < 0.5 and customer_orders > 10:
        return {
            "decision": "APPROVE",
            "reason": "Medium risk, trusted customer",
            "requires_review": False,
        }
    
    # Flag for review
    if risk_score < 0.7:
        return {
            "decision": "FLAG_FOR_REVIEW",
            "reason": "Medium-high risk score",
            "requires_review": True,
            "suggested_reviewer": "fraud_team_l1",
        }
    
    # High risk - decline
    return {
        "decision": "DECLINE",
        "reason": "High risk score",
        "requires_review": True,
        "suggested_reviewer": "fraud_team_l2",
    }


def main():
    # Connect to the mesh
    client = RedbClient.connect(
        mesh_url="redb://localhost:9090",
        tenant_id="acme-corp",
        app_id="fraud-detector",
        environment="production",
    )
    
    print("Fraud Detection Agent started. Waiting for orders...")
    
    # Process orders from the fraud review pool
    for task in client.agent(pool="fraud.orders", purpose="fraud_scoring"):
        order_id = task.event.get("order_id")
        print(f"Evaluating order: {order_id}")
        
        try:
            # Fetch fraud signals context
            ctx = task.context(view="fraud_signals_v3")
            
            # Log what we're working with (respecting masking)
            print(f"  Amount: ${ctx.get('order_amount', 0):.2f}")
            print(f"  Customer orders: {ctx.get('total_customer_orders', 0)}")
            
            # Check provenance - important for model governance
            print(f"  Data sources: {ctx.provenance.source_systems}")
            
            # Calculate risk
            risk_score = calculate_risk_score(ctx)
            print(f"  Risk score: {risk_score:.2f}")
            
            # Make decision
            decision = make_decision(risk_score, ctx)
            print(f"  Decision: {decision['decision']}")
            
            # Emit the decision with full context
            client.emit(
                product="orders.fraud_decisions",
                event={
                    "order_id": order_id,
                    "risk_score": risk_score,
                    **decision,
                    # Include provenance for audit
                    "context_request_id": ctx.provenance.request_id,
                    "model_version": "fraud-v3.2.1",
                },
                idempotency_key=f"fraud-decision-{task.id}"
            )
            
            task.ack()
            print(f"  Completed: {order_id}")
            
        except Exception as e:
            print(f"  Error evaluating {order_id}: {e}")
            task.reject(reason=str(e), retry=True)
    
    client.disconnect()


if __name__ == "__main__":
    main()
```

## Key Patterns Demonstrated

### 1. Pre-Aggregated Signals

```python
ctx = task.context(view="fraud_signals_v3")
```

The view contains pre-computed signals:
- `customer_avg_order` - not raw transactions
- `orders_last_24h` - pre-counted velocity
- `previous_fraud_flags` - aggregated flags

The agent doesn't query raw transaction tables.

### 2. Model Governance

```python
# Track provenance for model audit
"context_request_id": ctx.provenance.request_id,
"model_version": "fraud-v3.2.1",
```

Every decision records:
- What context was used (request ID links to full provenance)
- What model made the decision
- Full audit trail

### 3. Risk-Based Decisions

```python
decision = make_decision(risk_score, ctx)
```

Clear decision logic with:
- Thresholds for auto-approve/decline
- Routing for human review
- Documented reasons

### 4. Idempotent Emissions

```python
idempotency_key=f"fraud-decision-{task.id}"
```

Same order won't get multiple decisions on retry.

## View Definition (Mesh Side)

The `fraud_signals_v3` view might include:

```yaml
name: fraud_signals_v3
description: "Aggregated fraud signals for order evaluation"

fields:
  # Order details
  - name: order_id
    type: string
    key: true
  - name: order_amount
    type: decimal
  - name: order_timestamp
    type: timestamp
  
  # Customer signals (aggregated)
  - name: customer_id
    type: string
    sensitivity: internal
  - name: customer_age_days
    type: integer
  - name: total_customer_orders
    type: integer
  - name: customer_avg_order
    type: decimal
  
  # Velocity signals
  - name: orders_last_24h
    type: integer
  - name: orders_last_7d
    type: integer
  
  # Risk indicators
  - name: shipping_billing_mismatch
    type: boolean
  - name: high_risk_geography
    type: boolean
  - name: previous_fraud_flags
    type: integer
  
  # Note: No raw transaction history
  # Note: No PII like addresses

allowed_purposes:
  - fraud_scoring
  - fraud_review
  - model_training  # With additional controls
```

## Horizontal Scaling

To scale the fraud agent:

```bash
# Run multiple instances - mesh load balances automatically
python fraud_agent.py &
python fraud_agent.py &
python fraud_agent.py &
```

Each instance:
- Gets unique instance ID
- Receives balanced workload
- Has independent audit trail

## What's Different from Traditional Approaches

| Traditional | reDB |
|-------------|------|
| Query transaction tables | Fetch aggregated signals |
| Raw customer data | Pre-computed indicators |
| Manual feature engineering | View defines signals |
| No input provenance | Full context lineage |
| Manual audit logging | Automatic audit trail |
| Application-level scaling | Mesh-managed scaling |

