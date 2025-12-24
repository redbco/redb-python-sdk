# Core Concepts

This document explains the fundamental concepts of the reDB SDK and how they differ from traditional data access patterns.

## The Three Primitives

The entire SDK revolves around three primitives:

1. **Fetch Context** — Get governed, purpose-bound data
2. **Subscribe to Events** — React to triggers from the mesh
3. **Emit Facts** — Publish decisions and observations

Everything else is built on these primitives.

## Context (Not Objects)

### What is Context?

Context is the information an agent needs to reason and act correctly. It includes:

- **Data**: The actual field values
- **Schema**: Types, semantics, sensitivity classifications
- **Policy effects**: What was masked and why
- **Provenance**: Where the data came from
- **Timing**: Snapshot time, freshness

### Context vs Objects

| Objects (ORM) | Context (reDB) |
|---------------|----------------|
| Mirror database tables | Logical shapes for purposes |
| Mutable, trackable | Immutable snapshots |
| Single database | Cross-system |
| Application manages persistence | Mesh manages everything |

### ContextRequest

To get context, you create a request:

```python
from redb import ContextRequest

request = ContextRequest(
    view="support_case_v3",      # The logical shape
    keys={"case_id": "C-123"},   # Instance identifier
    purpose="support_assist",     # Why you need it
    freshness_ms=5000,           # Max staleness (optional)
)
```

### ContextBundle

What you receive back:

```python
ctx = client.context.fetch(...)

# Data access
customer_name = ctx["customer_name"]
status = ctx.get("status", "unknown")

# Schema inspection
for field_name, metadata in ctx.schema.fields.items():
    print(f"{field_name}: {metadata.data_type}, sensitivity={metadata.sensitivity}")
    if metadata.is_masked:
        print(f"  Masked: {metadata.masking_reason}")

# Provenance
for source in ctx.provenance.sources:
    print(f"Data from: {source.system}")
```

## Data Products

### What is a Data Product?

A Data Product is a governed, discoverable unit of data in the mesh. Products:

- Have clear ownership
- Are versioned with schemas
- Support specific capabilities (fetch, emit, subscribe)
- Are discoverable via catalog

### Products vs Tables

| Tables | Products |
|--------|----------|
| Physical storage | Logical contracts |
| Schema is technical | Schema includes governance |
| Access via SQL | Access via mesh protocols |
| Single database | May span systems |

### Working with Products

```python
# Discover available products
catalog = ProductCatalog(client)
products = catalog.list_products(domain="orders")

for product in products:
    print(f"{product.name}: {product.description}")
    print(f"  Capabilities: {product.capabilities}")

# Emit to a product
client.emit(
    product="orders.actions",  # Target product
    event={...},
)
```

## Events and Streams

### Agent Pools

Agents subscribe to **pools** rather than raw message queues. The mesh:

- Distributes events across pool members
- Handles load balancing automatically
- Manages retries and failures
- Tracks acknowledgments

```python
# Join a pool
for task in client.agent(pool="fraud.reviewers", purpose="fraud_review"):
    # Process task
    task.ack()
```

### Events vs Messages

| Messages | Events |
|----------|--------|
| Raw payloads | Typed, governed |
| Manual offset management | Mesh-managed |
| Application handles retries | Built-in retry |
| No context integration | Context hints included |

## Emissions

### Facts, Not Mutations

Agents don't write to databases. They emit **facts** (observations) and **actions** (decisions):

```python
# NOT: database.execute("UPDATE orders SET status = 'approved'")
# YES: Emit the decision as a fact
client.emit(
    product="orders.actions",
    event={
        "order_id": "ORD-123",
        "action": "APPROVE",
        "confidence": 0.95,
        "model_version": "fraud-v3",
    },
    idempotency_key="decision-abc123"
)
```

### Why Emit Instead of Mutate?

1. **Audit trail**: Every decision is recorded
2. **Decoupling**: Agents don't need database access
3. **Idempotency**: Built-in exactly-once semantics
4. **Routing**: Mesh handles downstream consumers
5. **Governance**: Emissions are policy-checked

## Identity

### Two-Level Identity

Every SDK client has identity at two levels:

1. **AppIdentity**: What application is this?
   - Tenant, app ID, environment
   - Consistent across instances

2. **InstanceIdentity**: Which specific instance?
   - Unique per running process
   - Enables per-instance tracking

```python
client = RedbClient.connect(
    mesh_url="redb://localhost:9090",
    tenant_id="acme-corp",       # App identity
    app_id="fraud-detector",
    environment="production",
)

# Instance identity is auto-generated
print(client.instance_identity.instance_id)
```

### Why Instance-Aware?

- **Load balancing**: Mesh distributes work across instances
- **Audit**: Track which instance made decisions
- **Governance**: Per-instance quotas and policies
- **Failure handling**: Graceful task redistribution

## Summary

| Concept | What It Is | Not Like |
|---------|------------|----------|
| Context | Governed data snapshot | ORM objects |
| Views | Logical data shapes | Database tables |
| Products | Governed data contracts | Raw databases |
| Pools | Managed agent groups | Message queues |
| Emissions | Published facts | Database writes |
| Identity | App + instance | Connection strings |

See the next sections for deeper dives into each area.

