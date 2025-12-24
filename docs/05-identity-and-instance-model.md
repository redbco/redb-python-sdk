# Identity and Instance Model

This document explains how the reDB mesh tracks application and instance identity, and why this matters for agent systems.

## Two-Level Identity

The mesh uses a two-level identity model:

1. **AppIdentity**: Identifies the application
2. **InstanceIdentity**: Identifies this specific running instance

### Why Two Levels?

| Level | Used For |
|-------|----------|
| App | Policy enforcement, quota management, audit grouping |
| Instance | Load balancing, per-instance tracking, task assignment |

## AppIdentity

### What It Contains

```python
from redb.identity import AppIdentity

app = AppIdentity(
    tenant_id="acme-corp",           # Multi-tenant deployment
    app_id="fraud-detector",          # Registered application ID
    app_name="Fraud Detection Agent", # Human-readable name
    environment="production",         # Deployment environment
    version="2.1.0",                  # Application version
    build_metadata={                  # Optional build info
        "commit": "abc123",
        "build_number": "1234",
    },
)
```

### Creating from Config

```python
from redb import RedbConfig
from redb.identity import AppIdentity

config = RedbConfig(
    mesh_url="redb://localhost:9090",
    tenant_id="acme-corp",
    app_id="fraud-detector",
    environment="production",
)

# AppIdentity is created automatically from config
app = AppIdentity.from_config(config)
```

### What It's Used For

- **Policy enforcement**: "This app can access these views"
- **Quota management**: "This app can make N requests/minute"
- **Audit grouping**: "All requests from this app"
- **Environment separation**: "Production vs staging"

## InstanceIdentity

### What It Contains

```python
from redb.identity import InstanceIdentity

instance = InstanceIdentity(
    instance_id="550e8400-e29b-41d4-a716-446655440000",
    agent_id="worker-1",              # Optional agent identifier
    agent_role="fraud_review",        # Optional role
    started_at=datetime.now(UTC),     # Start time
    hostname="worker-pod-abc",        # For debugging
)
```

### Generating Instance Identity

```python
# Auto-generate a new instance identity
instance = InstanceIdentity.generate()
print(instance.instance_id)  # New UUID

# With agent information
instance = InstanceIdentity.generate(
    agent_id="worker-1",
    agent_role="fraud_review"
)
```

### What It's Used For

- **Load balancing**: "Route next task to instance X"
- **Task tracking**: "Instance X is processing task Y"
- **Audit trails**: "This decision was made by instance X"
- **Failure handling**: "Instance X died, redistribute tasks"

## Registration with the Mesh

### What Happens on Connect

When you connect to the mesh:

1. SDK generates/uses identity
2. Registers with mesh
3. Mesh assigns registration ID
4. Mesh starts tracking this instance

```python
client = RedbClient.connect(
    mesh_url="redb://localhost:9090",
    tenant_id="acme-corp",
    app_id="fraud-detector",
)

# Check identities
print(client.app_identity.app_id)          # "fraud-detector"
print(client.instance_identity.instance_id) # UUID
```

### Registration Details

```python
# After connecting, the client has a registration
registration = client._registration

print(registration.registration_id)  # Mesh-assigned ID
print(registration.registered_at)    # When registered
print(registration.capabilities)     # Acknowledged capabilities
```

## Instance-Aware Features

### Load Balancing

The mesh distributes work across instances:

```
Pool: fraud.reviewers
├── Instance A (instance_id: abc)
│   └── Processing: task-1, task-2
├── Instance B (instance_id: def)
│   └── Processing: task-3
└── Instance C (instance_id: ghi)
    └── Processing: task-4, task-5
```

When Instance B crashes, tasks are redistributed:

```
Pool: fraud.reviewers
├── Instance A (instance_id: abc)
│   └── Processing: task-1, task-2, task-3 (redistributed)
└── Instance C (instance_id: ghi)
    └── Processing: task-4, task-5
```

### Per-Instance Audit

Every action is tracked per-instance:

```python
# In the audit log:
{
    "action": "context_fetch",
    "view": "customer_v2",
    "purpose": "fraud_review",
    "app_id": "fraud-detector",
    "instance_id": "abc123",  # Specific instance
    "timestamp": "2024-01-15T10:30:00Z"
}
```

### Per-Instance Quotas

The mesh can limit per-instance:

```yaml
# In mesh configuration
quotas:
  - app_id: fraud-detector
    limits:
      requests_per_second: 100  # Per app
      requests_per_second_per_instance: 20  # Per instance
      max_concurrent_tasks: 10  # Per instance
```

## Agent Instances

### Multiple Agents per Process

A single process can host multiple agents:

```python
# Base instance identity
instance = InstanceIdentity.generate()

# Create agent-specific identities
fraud_agent = instance.with_agent("fraud-worker", role="fraud_review")
quality_agent = instance.with_agent("quality-worker", role="quality_check")

# Both share the same instance_id but have different agent_id
print(fraud_agent.instance_id)   # Same
print(quality_agent.instance_id) # Same
print(fraud_agent.agent_id)      # "fraud-worker"
print(quality_agent.agent_id)    # "quality-worker"
```

### Scaling Agents

To scale horizontally, just run more instances:

```bash
# Each instance gets a unique identity
python fraud_agent.py &  # instance_id: abc
python fraud_agent.py &  # instance_id: def
python fraud_agent.py &  # instance_id: ghi
```

The mesh automatically load-balances across all instances in the pool.

## Identity in Context

### Context Requests Include Identity

Every context request is made with identity:

```
Request:
  view: customer_v2
  keys: {id: 123}
  purpose: fraud_review
  identity:
    app_id: fraud-detector
    instance_id: abc123
```

This enables:
- Policy evaluation based on who's asking
- Audit logging of who accessed what
- Rate limiting per app/instance

### Emissions Include Identity

Emitted facts are attributed to the instance:

```
Emission:
  product: orders.actions
  event: {order_id: 123, decision: APPROVE}
  source:
    app_id: fraud-detector
    instance_id: abc123
```

## Graceful Shutdown

### Why It Matters

When an instance shuts down gracefully:

1. In-flight tasks are released
2. Mesh redistributes to other instances
3. No tasks are lost

```python
def shutdown():
    # Disconnect gracefully
    client.disconnect()
    # Tasks are redistributed, not lost

# On SIGTERM
signal.signal(signal.SIGTERM, lambda s, f: shutdown())
```

### Ungraceful Shutdown

If an instance crashes:

1. Mesh detects via heartbeat timeout
2. Tasks are redistributed
3. May have duplicate processing (use idempotency keys!)

## Best Practices

### Always Specify App Identity

```python
# GOOD: Clear app identity
client = RedbClient.connect(
    mesh_url="...",
    tenant_id="acme-corp",
    app_id="fraud-detector",
    environment="production"
)

# BAD: Anonymous client
client = RedbClient.connect(mesh_url="...")
```

### Use Idempotency Keys

```python
# Protect against duplicate processing after failover
client.emit(
    product="orders.actions",
    event={...},
    idempotency_key=task.id  # Same task = same key
)
```

### Handle Shutdown Gracefully

```python
import signal

def shutdown(sig, frame):
    client.disconnect()
    sys.exit(0)

signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)
```

## Summary

| Concept | Purpose |
|---------|---------|
| AppIdentity | Identify the application for policy/audit |
| InstanceIdentity | Identify this specific instance for tracking |
| Registration | Mesh acknowledgment of instance |
| Load balancing | Distribute work across instances |
| Graceful shutdown | Clean task redistribution |

The mesh is fully instance-aware. This enables horizontal scaling of agents with built-in load balancing, failure recovery, and per-instance audit trails.

