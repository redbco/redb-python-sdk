# Streams and Triggers

This document explains how to build event-driven agents using streams, agent pools, and triggers.

## Event-Driven Agents

### The Pattern

Instead of polling or manual scheduling, agents:
1. Subscribe to a pool
2. Receive tasks from the mesh
3. Process tasks (fetch context, make decisions)
4. Emit results
5. Acknowledge completion

The mesh handles distribution, retries, and failure recovery.

### Basic Agent Loop

```python
from redb import RedbClient

client = RedbClient.connect(
    mesh_url="redb://localhost:9090",
    app_id="fraud-detector",
)

for task in client.agent(pool="fraud.reviewers", purpose="fraud_review"):
    # Get context for this task
    ctx = task.context(view="fraud_signals_v2")
    
    # Process
    decision = evaluate_fraud_risk(ctx.data)
    
    # Emit result
    client.emit(
        product="orders.actions",
        event={"order_id": ctx["order_id"], "decision": decision},
        idempotency_key=task.id
    )
    
    # Acknowledge
    task.ack()
```

## Agent Pools

### What is a Pool?

A pool is a logical group of agent instances that process the same type of work. The mesh:

- Routes events to pools
- Load-balances across instances
- Tracks which instance handles each task
- Handles failures and retries

### Pool vs Queue

| Message Queue | Agent Pool |
|---------------|------------|
| Manual partitioning | Automatic distribution |
| Consumer groups | Pool membership |
| Offset management | Mesh-managed |
| Manual retries | Built-in retry |
| Application handles failures | Mesh redistributes |

### Subscribing to a Pool

```python
# Method 1: Agent iterator (recommended)
for task in client.agent(pool="fraud.reviewers", purpose="fraud_review"):
    process(task)
    task.ack()

# Method 2: Stream subscription (more control)
subscription = client.streams.subscribe(
    pool="fraud.reviewers",
    purpose="fraud_review",
    max_inflight=5,  # Process up to 5 concurrently
    timeout_ms=30000  # 30 second task timeout
)

for task in subscription:
    process(task)
    task.ack()
```

### Pool Configuration

```python
# Single-threaded processing (simple)
for task in client.agent(pool="my.pool", purpose="...", max_inflight=1):
    ...

# Concurrent processing (advanced)
for task in client.agent(pool="my.pool", purpose="...", max_inflight=10):
    # Handle concurrent tasks
    ...
```

## Agent Tasks

### Task Lifecycle

1. **Assigned**: Mesh assigns task to instance
2. **Processing**: Instance works on task
3. **Acknowledged**: Instance confirms success
4. **Rejected**: Instance reports failure (may retry)

### Working with Tasks

```python
for task in client.agent(pool="...", purpose="..."):
    # Task metadata
    print(f"Task ID: {task.id}")
    print(f"Attempt: {task.attempt}")
    print(f"Deadline: {task.deadline}")
    
    # Access the event that triggered this task
    event = task.event
    print(f"Event type: {event.event_type}")
    print(f"Payload: {event.payload}")
    
    # Fetch context with task's context hints
    ctx = task.context(view="my_view")
    
    # Or with explicit keys
    ctx = task.context(
        view="order_v2",
        keys={"order_id": event["order_id"]}
    )
```

### Acknowledging Tasks

```python
for task in client.agent(...):
    try:
        result = process(task)
        
        # Success - acknowledge
        task.ack()
        
    except TemporaryError:
        # Temporary failure - reject with retry
        task.reject(reason="Service unavailable", retry=True)
        
    except PermanentError as e:
        # Permanent failure - reject without retry
        task.reject(reason=str(e), retry=False)
```

### Handling Timeouts

```python
for task in client.agent(...):
    if task.is_expired:
        # Task exceeded deadline
        task.reject(reason="Timeout", retry=True)
        continue
    
    # Check remaining time
    remaining = task.deadline - datetime.now()
    if remaining < timedelta(seconds=5):
        # Not enough time, let it retry
        task.reject(reason="Insufficient time", retry=True)
        continue
    
    process(task)
    task.ack()
```

## Events

### EventBundle

Events are delivered as bundles with metadata:

```python
event = task.event

# Core fields
event.event_id      # Unique identifier
event.event_type    # Type (e.g., "order.created")
event.payload       # The event data

# Source information
event.source.product    # Originating product
event.source.partition  # Partition (if any)
event.source.offset     # Offset in stream

# Timing
event.produced_at    # When event was produced
event.delivered_at   # When delivered to this agent
event.age_ms         # Age in milliseconds

# Context hints
event.context_hints  # Suggested keys for context fetch
```

### Using Context Hints

Events can include hints about what context to expand:

```python
for task in client.agent(...):
    # Event might include hints like {"order_id": "ORD-123"}
    hints = task.event.context_hints
    
    # Use hints directly
    ctx = task.context(view="order_v2")  # Uses hints as keys
    
    # Or be explicit
    ctx = task.context(
        view="order_v2",
        keys={"order_id": hints["order_id"]}
    )
```

## Triggers (Advanced)

### What are Triggers?

Triggers define conditions that route events to pools. Instead of hard-coding routing, you declare what should trigger agent work.

### Trigger Types

| Type | Description |
|------|-------------|
| `event` | Triggered by specific event types |
| `schedule` | Triggered on a schedule |
| `condition` | Triggered when conditions are met |

### Example Trigger Definition

```python
# Note: Triggers are typically defined in mesh configuration,
# not in SDK code. This shows the concept:

trigger = Trigger(
    name="high_value_orders",
    trigger_type=TriggerType.EVENT,
    pool="fraud.reviewers",
    event_types=["order.created"],
    conditions=[
        TriggerCondition(
            field="payload.total",
            operator=ConditionOperator.GREATER_THAN,
            value=1000
        ),
    ],
)
```

### Condition Operators

| Operator | Description |
|----------|-------------|
| `eq` | Equals |
| `ne` | Not equals |
| `gt` | Greater than |
| `lt` | Less than |
| `contains` | Contains substring |
| `matches` | Regex match |
| `exists` | Field exists |

## Patterns

### Graceful Shutdown

```python
import signal

running = True

def shutdown(sig, frame):
    global running
    running = False

signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)

subscription = client.streams.subscribe(...)

while running:
    for task in subscription:
        if not running:
            task.reject(reason="Shutting down", retry=True)
            break
        process(task)
        task.ack()

# Close cleanly
subscription.close()
client.disconnect()
```

### Error Handling with Retries

```python
MAX_ATTEMPTS = 3

for task in client.agent(...):
    if task.attempt > MAX_ATTEMPTS:
        # Too many retries - dead letter
        task.reject(reason="Max attempts exceeded", retry=False)
        continue
    
    try:
        process(task)
        task.ack()
    except Exception as e:
        # Let mesh retry
        task.reject(reason=str(e), retry=True)
```

### Idempotent Processing

```python
for task in client.agent(...):
    # Use task ID as idempotency key
    # If this task was already processed, emit is a no-op
    client.emit(
        product="results",
        event={"decision": "APPROVE"},
        idempotency_key=task.id  # Ensures exactly-once
    )
    task.ack()
```

## Anti-Patterns

### Don't Poll for Work

```python
# BAD: Polling pattern
while True:
    tasks = get_pending_tasks()
    for task in tasks:
        process(task)
    time.sleep(1)

# GOOD: Event-driven pattern
for task in client.agent(...):
    process(task)
    task.ack()
```

### Don't Skip Acknowledgment

```python
# BAD: No acknowledgment
for task in client.agent(...):
    process(task)
    # Task will timeout and retry!

# GOOD: Always acknowledge
for task in client.agent(...):
    process(task)
    task.ack()
```

### Don't Ignore Failures

```python
# BAD: Swallowing errors
for task in client.agent(...):
    try:
        process(task)
    except:
        pass  # Task never acknowledged, will timeout

# GOOD: Explicit error handling
for task in client.agent(...):
    try:
        process(task)
        task.ack()
    except Exception as e:
        task.reject(reason=str(e), retry=True)
```

## Summary

- **Pools** are managed groups of agent instances
- **Tasks** are units of work assigned by the mesh
- **Events** trigger tasks with full metadata
- Always **acknowledge** or **reject** tasks
- Use **idempotency keys** for exactly-once semantics
- Let the mesh handle distribution and retries

