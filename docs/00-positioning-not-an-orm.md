# Why reDB is NOT an ORM

This document explains the fundamental difference between reDB and ORMs, why this distinction matters, and how it shapes the SDK design.

## The Core Difference

**ORMs ask:** "How do I map database rows to objects?"

**reDB asks:** "What context does an agent need to reason and act correctly?"

This is not a subtle distinction. It leads to fundamentally different:
- APIs
- Mental models
- Capabilities
- Architectures

## What ORMs Do

Object-Relational Mappers (ORMs) provide:
- **Object-table mapping**: Python classes that mirror database tables
- **Sessions**: Stateful containers that track object changes
- **Implicit persistence**: Call `.save()` to write back to the database
- **Query builders**: Programmatic SQL construction
- **Relationship navigation**: `order.customer.addresses[0]`

ORMs are designed for **applications that own their data** and need convenient CRUD operations.

## What reDB Does

reDB provides:
- **Context views**: Logical, governed shapes of data
- **Purpose-bound access**: Every request declares why it needs the data
- **Policy-enforced responses**: The mesh applies masking, filtering, and governance
- **Provenance**: Full lineage and audit trail
- **Emissions**: Facts and actions, not database mutations

reDB is designed for **agents that consume data** from many sources and need explainability.

## Concrete Differences

| ORM Pattern | reDB Equivalent | Why Different |
|-------------|-----------------|---------------|
| `User.query.get(id)` | `client.context.fetch(view="user_context", keys={"id": id}, purpose="...")` | Purpose is explicit |
| `user.name = "..."` | Not supported | Agents emit, don't mutate |
| `session.commit()` | `client.emit(product="...", event={...})` | Facts, not mutations |
| `User.addresses` | Part of the context view | Views are pre-shaped |
| `session.add(obj)` | Not supported | No object tracking |

## Code Comparison

### ORM Style (NOT reDB)

```python
# ORM: Object-oriented, stateful, implicit
from myorm import Session, User, Order

session = Session()
user = session.query(User).get(123)
user.name = "New Name"
order = Order(user_id=user.id, total=100)
session.add(order)
session.commit()  # Implicit write
```

### reDB Style

```python
# reDB: Declarative, stateless, explicit
from redb import RedbClient

client = RedbClient.connect(mesh_url="redb://localhost:9090")

# Fetch context (not objects)
ctx = client.context.fetch(
    view="customer_context_v2",
    keys={"customer_id": "123"},
    purpose="order_review"
)

# Access governed, typed data
print(ctx.data["name"])  # May be masked based on policy
print(ctx.schema.masked_fields)  # Know what was masked

# Emit decisions (not mutations)
client.emit(
    product="orders.decisions",
    event={
        "customer_id": "123",
        "decision": "APPROVE",
        "reason": "Low risk score"
    },
    idempotency_key="decision-abc123"
)
```

## Why This Matters for Agents

Autonomous agents have different needs than traditional applications:

1. **Multi-source data**: Agents need data from many systems, not one database
2. **Governance**: Every access must be auditable and policy-compliant
3. **Explainability**: Agents must know what data they received and why
4. **Statelessness**: Agents should not manage database connections or transactions
5. **Scale**: Agent pools must be horizontally scalable without coordination

ORMs are optimized for none of these requirements.

## The Mental Model Shift

Stop thinking about:
- Tables and rows
- Objects and attributes
- Sessions and transactions
- Joins and queries

Start thinking about:
- Context views and bundles
- Purpose and policy
- Provenance and lineage
- Facts and actions

## Summary

| Concept | ORM | reDB |
|---------|-----|------|
| Primary abstraction | Objects | Context bundles |
| Access pattern | Query tables | Request views |
| Mutations | Save objects | Emit facts |
| State management | Sessions | Stateless |
| Governance | External | Built-in |
| Target user | Application developers | Agent builders |

reDB is not a better ORM. It is a different tool for a different job.

If you need an ORM, use SQLAlchemy, Django ORM, or similar. They are excellent at what they do.

If you need governed context delivery for autonomous agents, use reDB.

