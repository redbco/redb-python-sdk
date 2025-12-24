# Quickstart

Get started with the reDB Python SDK in minutes.

## Installation

```bash
pip install redb-sdk
```

Or with uv:

```bash
uv add redb-sdk
```

## Your First Context Fetch

The most basic operation is fetching context:

```python
from redb import RedbClient

# Connect to the mesh
client = RedbClient.connect(
    mesh_url="redb://localhost:9090",
    app_id="my-agent",
)

# Fetch context for a support case
ctx = client.context.fetch(
    view="support_case_v3",
    keys={"case_id": "C-123"},
    purpose="support_assist"
)

# Access the data
print(f"Customer: {ctx.data['customer_name']}")
print(f"Status: {ctx.data['status']}")

# Check what was masked
if ctx.schema.masked_fields:
    print(f"Masked fields: {ctx.schema.masked_fields}")
```

## Key Concepts

### Views, Not Tables

You don't query tables. You request **context views** — logical, governed shapes of data:

```python
# NOT: SELECT * FROM customers WHERE id = 123
# YES: Give me the customer context for support purposes
ctx = client.context.fetch(
    view="customer_context_v2",  # A defined context shape
    keys={"customer_id": "123"},  # Instance identifier
    purpose="support_assist"  # Why you need it
)
```

### Purpose is Required

Every access declares its purpose. The mesh uses this to:
- Apply appropriate policies
- Determine what to mask
- Create audit trails

```python
# Same view, different purposes = potentially different results
support_ctx = client.context.fetch(
    view="customer_v2",
    keys={"id": "123"},
    purpose="support_assist"  # May see contact info
)

analytics_ctx = client.context.fetch(
    view="customer_v2",
    keys={"id": "123"},
    purpose="aggregate_analytics"  # Contact info masked
)
```

### Context Bundles Include Metadata

What you get back isn't just data — it's a bundle with:

```python
ctx = client.context.fetch(...)

# The actual data
ctx.data["field_name"]

# Schema information
ctx.schema.fields["email"].sensitivity
ctx.schema.masked_fields

# Provenance
ctx.provenance.sources
ctx.provenance.policies_applied

# Timing
ctx.snapshot_time
ctx.freshness_ms
```

## Building an Agent

Here's a simple event-driven agent:

```python
from redb import RedbClient

client = RedbClient.connect(
    mesh_url="redb://localhost:9090",
    app_id="fraud-detector",
)

# Subscribe to an agent pool
for task in client.agent(pool="fraud.reviewers", purpose="fraud_review"):
    # Get context for this task
    ctx = task.context(view="fraud_signals_v2")
    
    # Your agent logic
    risk_score = calculate_risk(ctx.data)
    decision = "APPROVE" if risk_score < 0.5 else "FLAG"
    
    # Emit the decision
    client.emit(
        product="orders.actions",
        event={
            "order_id": ctx["order_id"],
            "decision": decision,
            "risk_score": risk_score,
        },
        idempotency_key=task.id
    )
    
    # Acknowledge completion
    task.ack()
```

## What's Different from ORMs

If you're coming from SQLAlchemy, Django ORM, or similar:

| You're used to... | In reDB... |
|-------------------|------------|
| `Model.query.get(id)` | `client.context.fetch(view=..., keys=...)` |
| `obj.save()` | Not supported — emit facts instead |
| `session.commit()` | No sessions — stateless by design |
| Lazy loading | Views are complete shapes |
| Raw SQL | Views are pre-defined |

See [Why reDB is NOT an ORM](./00-positioning-not-an-orm.md) for more details.

## Next Steps

- [Core Concepts](./02-core-concepts.md) — Deeper dive into the mental model
- [Context Views and Products](./03-context-views-and-products.md) — Understanding data organization
- [Streams and Triggers](./04-streams-and-triggers.md) — Event-driven patterns
- [Examples](./08-examples-by-scenario/) — Real-world use cases

