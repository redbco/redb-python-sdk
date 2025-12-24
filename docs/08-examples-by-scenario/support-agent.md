# Support Agent Example

This example shows how to build a customer support agent that handles support tickets using the reDB SDK.

## Scenario

A support agent that:
1. Receives new support tickets via event stream
2. Fetches customer context
3. Analyzes the issue
4. Suggests responses or escalates
5. Emits decisions for tracking

## Why NOT an ORM

An ORM approach would:
```python
# ORM Pattern (NOT reDB)
ticket = Ticket.query.get(ticket_id)
customer = ticket.customer  # Lazy load
orders = customer.orders.filter(status='recent')  # More queries
ticket.status = 'processed'
ticket.save()
```

Problems:
- Multiple database round trips
- No governance on customer data access
- No audit trail of what was accessed
- No masking of sensitive data

reDB approach:
```python
# reDB Pattern
ctx = client.context.fetch(
    view="support_ticket_context_v2",  # All needed data in one view
    keys={"ticket_id": ticket_id},
    purpose="support_resolution"  # Purpose-bound, governed
)
# One call, governed access, full audit trail
```

## Complete Example

```python
#!/usr/bin/env python3
"""
Support Agent using reDB SDK.

Processes support tickets by fetching governed context,
analyzing issues, and emitting resolution decisions.
"""

from redb import RedbClient

def analyze_ticket(ctx):
    """Analyze ticket context and suggest resolution."""
    priority = ctx.get("priority", "normal")
    customer_tier = ctx.get("customer_tier", "standard")
    issue_type = ctx.get("issue_type", "general")
    
    # Check for VIP escalation
    if customer_tier == "enterprise" and priority == "high":
        return {
            "action": "ESCALATE",
            "reason": "Enterprise high-priority ticket",
            "suggested_team": "enterprise_support",
        }
    
    # Check for refund requests
    if issue_type == "refund":
        order_total = ctx.get("related_order_total", 0)
        if order_total < 100:
            return {
                "action": "AUTO_APPROVE_REFUND",
                "reason": "Small order auto-approval",
                "amount": order_total,
            }
        else:
            return {
                "action": "ESCALATE",
                "reason": "Large refund requires approval",
                "suggested_team": "refund_review",
            }
    
    # Default: suggest response
    return {
        "action": "SUGGEST_RESPONSE",
        "template": f"standard_{issue_type}_response",
        "confidence": 0.85,
    }


def main():
    # Connect to the mesh
    client = RedbClient.connect(
        mesh_url="redb://localhost:9090",
        tenant_id="acme-corp",
        app_id="support-agent",
        environment="production",
    )
    
    print("Support Agent started. Waiting for tickets...")
    
    # Process tickets from the support pool
    for task in client.agent(pool="support.tickets", purpose="support_resolution"):
        ticket_id = task.event.get("ticket_id")
        print(f"Processing ticket: {ticket_id}")
        
        try:
            # Fetch context for this ticket
            ctx = task.context(view="support_ticket_context_v2")
            
            # Check what data we received
            print(f"  Customer: {ctx.get('customer_name', '[masked]')}")
            print(f"  Priority: {ctx.get('priority')}")
            print(f"  Issue: {ctx.get('issue_type')}")
            
            # Note masked fields (for debugging)
            if ctx.schema.masked_fields:
                print(f"  Masked fields: {ctx.schema.masked_fields}")
            
            # Analyze and decide
            decision = analyze_ticket(ctx)
            print(f"  Decision: {decision['action']}")
            
            # Emit the decision
            client.emit(
                product="support.decisions",
                event={
                    "ticket_id": ticket_id,
                    **decision,
                    "context_snapshot_time": ctx.snapshot_time.isoformat(),
                },
                idempotency_key=f"decision-{task.id}"
            )
            
            # Acknowledge successful processing
            task.ack()
            print(f"  Completed: {ticket_id}")
            
        except Exception as e:
            print(f"  Error processing {ticket_id}: {e}")
            task.reject(reason=str(e), retry=True)
    
    client.disconnect()


if __name__ == "__main__":
    main()
```

## Key Patterns Demonstrated

### 1. Purpose-Bound Context

```python
ctx = task.context(view="support_ticket_context_v2")
```

The view includes everything the support agent needs:
- Ticket details
- Customer information (appropriately masked)
- Related orders (summary, not raw data)

### 2. Handling Masked Data

```python
# Check what was masked
if ctx.schema.masked_fields:
    print(f"Masked fields: {ctx.schema.masked_fields}")

# Use safe access
customer_name = ctx.get('customer_name', '[masked]')
```

### 3. Decision Emission

```python
client.emit(
    product="support.decisions",
    event={
        "ticket_id": ticket_id,
        **decision,
    },
    idempotency_key=f"decision-{task.id}"
)
```

Decisions are emitted as facts, not database writes.

### 4. Idempotent Processing

```python
idempotency_key=f"decision-{task.id}"
```

If the task is reprocessed (retry), the same decision won't be emitted twice.

## View Definition (Mesh Side)

The `support_ticket_context_v2` view might be defined as:

```yaml
name: support_ticket_context_v2
description: "Context for support ticket resolution"

fields:
  - name: ticket_id
    type: string
    key: true
  - name: customer_name
    type: string
    sensitivity: internal
  - name: customer_email
    type: string
    sensitivity: restricted
  - name: customer_tier
    type: string
  - name: priority
    type: string
  - name: issue_type
    type: string
  - name: description
    type: text
  - name: related_order_id
    type: string
  - name: related_order_total
    type: decimal
  - name: created_at
    type: timestamp

allowed_purposes:
  - support_resolution
  - quality_review

policies:
  - purpose: support_resolution
    mask:
      - customer_email  # Support doesn't need exact email
```

## Running This Example

1. Ensure the mesh is running
2. Configure the view in the mesh
3. Run the agent:

```bash
python support_agent.py
```

The agent will wait for tickets and process them as they arrive.

## What's Different from Traditional Approaches

| Traditional | reDB |
|-------------|------|
| Query ticket table | Fetch ticket context view |
| Join customer table | Customer data in view |
| Raw email visible | Email masked per policy |
| Update ticket status | Emit decision event |
| Manual audit logging | Automatic audit trail |

