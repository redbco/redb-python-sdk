# Policy, Provenance, and Audit

This document explains how the reDB mesh enforces governance, tracks data lineage, and maintains audit trails.

## Policy Enforcement

### What is Policy?

Policies are rules that govern data access. The mesh enforces policies automatically — you don't implement them in the SDK.

Policies can:
- Control who can access what
- Determine what gets masked
- Enforce purpose restrictions
- Limit access based on context

### How Policy Affects Context

When you fetch context, the mesh applies policies:

```python
ctx = client.context.fetch(
    view="customer_v2",
    keys={"id": "123"},
    purpose="support_assist"  # Policy evaluates this
)

# Policy may have:
# - Masked sensitive fields
# - Filtered some records
# - Added access logs
```

### Checking Policy Effects

```python
ctx = client.context.fetch(...)

# What policies were applied?
print(ctx.provenance.policies_applied)
# ["data_masking_v2", "pii_protection_v1"]

# What was masked?
for name in ctx.schema.masked_fields:
    field = ctx.schema.fields[name]
    print(f"{name}: {field.masking} - {field.masking_reason}")
# customer_ssn: REDACTED - Policy: pii_protection_v1
```

### Policy Violations

If a request violates policy, you get an explicit error:

```python
from redb.exceptions import PolicyViolationError

try:
    ctx = client.context.fetch(
        view="financial_records_v2",
        keys={"account_id": "123"},
        purpose="marketing"  # Not allowed for this view
    )
except PolicyViolationError as e:
    print(f"Policy violation: {e.message}")
    print(f"Policy: {e.policy_id}")
    print(f"Reason: {e.reason}")
```

## Sensitivity Classification

### Sensitivity Levels

Fields are classified by sensitivity:

| Level | Description | Examples |
|-------|-------------|----------|
| `public` | Public information | Company name, public stats |
| `internal` | Internal only | Employee ID, internal codes |
| `confidential` | Sensitive business | Revenue, contracts |
| `restricted` | PII, PHI, financial | SSN, medical records |
| `privileged` | Requires consent | Credit reports |

### Checking Sensitivity

```python
ctx = client.context.fetch(...)

for name, field in ctx.schema.fields.items():
    print(f"{name}:")
    print(f"  Sensitivity: {field.sensitivity}")
    print(f"  Is sensitive: {field.is_sensitive}")
```

### Acting on Sensitivity

```python
def process_customer(ctx):
    # Check sensitivity before processing
    email_field = ctx.schema.fields.get("email")
    
    if email_field and email_field.is_sensitive:
        # Handle with care
        if not ctx.is_field_masked("email"):
            log_sensitive_access("email", ctx.provenance)
        else:
            # Email was masked, use alternative
            use_masked_identifier(ctx)
```

## Masking

### Masking Types

When fields are masked, the type indicates how:

| Type | What Happens | Example |
|------|--------------|---------|
| `redacted` | Replaced with placeholder | `[REDACTED]` |
| `hashed` | Replaced with hash | `a1b2c3d4...` |
| `truncated` | Partially visible | `john...@email.com` |
| `generalized` | Made less specific | `94110` → `Bay Area` |
| `noise_added` | Statistical noise | `$50,123` → `$50,000` |
| `omitted` | Field removed | (not in data) |

### Checking Masking

```python
ctx = client.context.fetch(...)

# Quick check
if ctx.is_field_masked("ssn"):
    print("SSN is masked")

# Detailed check
ssn_meta = ctx.field_metadata("ssn")
if ssn_meta and ssn_meta.is_masked:
    print(f"Masking type: {ssn_meta.masking}")
    print(f"Reason: {ssn_meta.masking_reason}")
```

### Working with Masked Data

```python
def send_notification(ctx):
    # Check if we have actual email or masked
    email = ctx.get("customer_email")
    
    if email is None:
        # Field omitted
        raise ValueError("Email not available")
    
    if ctx.is_field_masked("customer_email"):
        # Field masked - can't actually use it
        raise ValueError(f"Email masked: {ctx.field_metadata('customer_email').masking_reason}")
    
    # Safe to use
    send_email(email, ...)
```

## Provenance

### What is Provenance?

Provenance tracks where data came from:
- Source systems
- When it was captured
- How it was assembled
- What transformations applied

### Provenance Information

```python
ctx = client.context.fetch(...)

prov = ctx.provenance

# When was this assembled?
print(f"Assembled at: {prov.assembled_at}")

# What mesh version?
print(f"Mesh version: {prov.mesh_version}")

# Request tracking
print(f"Request ID: {prov.request_id}")

# Sources
for source in prov.sources:
    print(f"Source: {source.system}")
    print(f"  Dataset: {source.dataset}")
    print(f"  Timestamp: {source.timestamp}")
    print(f"  Version: {source.version}")
```

### Using Provenance for Decisions

```python
def make_decision(ctx):
    # Check data freshness
    if ctx.freshness_ms and ctx.freshness_ms > 60000:
        # Data is more than 1 minute old
        raise StaleDataError("Context too stale for real-time decision")
    
    # Check sources
    if "legacy_system" in ctx.provenance.source_systems:
        # Log legacy access for migration tracking
        log_legacy_dependency(ctx.provenance)
    
    # Proceed with decision
    return evaluate(ctx.data)
```

### Provenance in Emissions

When you emit, your identity becomes part of the provenance chain:

```python
client.emit(
    product="orders.actions",
    event={"order_id": "123", "decision": "APPROVE"}
)

# The mesh records:
# - Who emitted (app_id, instance_id)
# - When (timestamp)
# - Context that informed decision (optional)
```

## Audit Trails

### What Gets Audited?

The mesh maintains audit trails for:

- Context fetches (who, what, when, purpose)
- Emissions (who, what, when)
- Policy decisions (what was masked/denied)
- Agent task processing (assignment, completion)

### SDK Audit Context

Every SDK operation includes audit context:

```
{
  "operation": "context_fetch",
  "timestamp": "2024-01-15T10:30:00Z",
  "identity": {
    "tenant_id": "acme-corp",
    "app_id": "fraud-detector",
    "instance_id": "abc123"
  },
  "request": {
    "view": "customer_v2",
    "keys": {"id": "123"},
    "purpose": "fraud_review"
  },
  "response": {
    "policies_applied": ["pii_protection_v1"],
    "fields_masked": ["ssn", "dob"],
    "latency_ms": 45
  }
}
```

### Correlation IDs

Use correlation IDs to trace related operations:

```python
import uuid

correlation_id = str(uuid.uuid4())

# All operations with same correlation ID
ctx = client.context.fetch(
    view="order_v2",
    keys={"id": "123"},
    purpose="fraud_review",
    correlation_id=correlation_id
)

client.emit(
    product="orders.actions",
    event={"decision": "APPROVE"},
    correlation_id=correlation_id
)
```

## Compliance Patterns

### Purpose Limitation

Always specify accurate purposes:

```python
# GOOD: Accurate purpose
ctx = client.context.fetch(
    view="customer_v2",
    keys={"id": "123"},
    purpose="fraud_review"  # Actually doing fraud review
)

# BAD: Lying about purpose
ctx = client.context.fetch(
    view="customer_v2",
    keys={"id": "123"},
    purpose="fraud_review"  # Actually doing marketing - violation!
)
```

### Data Minimization

Request only what you need:

```python
# Request specific view for purpose
# Views are designed for specific use cases
ctx = client.context.fetch(
    view="customer_basic_v2",  # Minimal view for support
    keys={"id": "123"},
    purpose="support_assist"
)

# Don't request full view when you don't need it
```

### Access Logging

For sensitive operations, log access:

```python
def access_sensitive_data(ctx):
    # Your application-level logging
    audit_log.info(
        "Accessed sensitive data",
        extra={
            "view": ctx.view,
            "keys": ctx.keys,
            "purpose": ctx.purpose,
            "request_id": ctx.provenance.request_id,
            "sensitive_fields_accessed": [
                f for f in ctx.data.keys()
                if ctx.field_metadata(f).is_sensitive
            ]
        }
    )
    
    return process(ctx.data)
```

## Summary

| Concept | What It Does |
|---------|--------------|
| Policy | Controls access, applies masking |
| Sensitivity | Classifies data by risk level |
| Masking | Protects sensitive data |
| Provenance | Tracks data lineage |
| Audit | Records all operations |

The mesh handles governance automatically. The SDK gives you visibility into what was applied and why.

Key practices:
- Always check for masking before using sensitive fields
- Use accurate purposes
- Include correlation IDs for tracing
- Log sensitive data access in your application

