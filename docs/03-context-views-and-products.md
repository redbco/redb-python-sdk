# Context Views and Data Products

This document explains how data is organized and accessed in reDB through context views and data products.

## Context Views

### What is a View?

A context view is a **logical, governed shape of data** designed for specific purposes. Views are NOT:

- Database tables
- SQL views
- API endpoints

Views are defined in the mesh and describe:
- What fields are included
- What keys identify an instance
- What purposes can access it
- What policies apply

### View Definition Example

```yaml
# This is defined in the mesh, not the SDK
name: support_case_v3
version: "3.2.0"
description: "Context for support case handling"

fields:
  - name: case_id
    type: string
    key: true
  - name: customer_name
    type: string
    sensitivity: internal
  - name: customer_email
    type: string
    sensitivity: restricted
    semantic_type: email
  - name: status
    type: string
  - name: created_at
    type: timestamp
  - name: notes
    type: string
    sensitivity: confidential

allowed_purposes:
  - support_assist
  - case_review
  - quality_audit

policies:
  - purpose: support_assist
    mask:
      - customer_email  # Masked for general support
  - purpose: case_review
    expose_all: true    # Reviewers see everything
```

### Fetching Context

```python
# Request a specific view
ctx = client.context.fetch(
    view="support_case_v3",     # View name
    keys={"case_id": "C-123"},  # Instance identifier
    purpose="support_assist",    # Access purpose
)

# The bundle reflects the view and policy
print(ctx.data["customer_name"])  # Available
print(ctx.data["customer_email"]) # May be "[MASKED]"

# Know what happened
print(ctx.schema.masked_fields)   # ["customer_email"]
```

### View vs Table Thinking

| Table Thinking | View Thinking |
|----------------|---------------|
| `SELECT * FROM cases WHERE id = ?` | `fetch(view="case_v3", keys={"id": ...})` |
| Join customers table | Customer data is part of the view |
| Filter by criteria | Views are complete shapes |
| Project specific columns | View defines available fields |

## Data Products

### What is a Data Product?

A Data Product is a **governed, discoverable unit of data** in the mesh. Think of products as published interfaces:

- **Owned**: Someone is responsible
- **Versioned**: Schema changes are tracked
- **Discoverable**: Agents can browse what's available
- **Governed**: Policies control access and use

### Product Capabilities

Products can support different operations:

```python
from redb.products import ProductCatalog

catalog = ProductCatalog(client)
product = catalog.get_product("orders.actions")

if product.supports_emit:
    # Can send events to this product
    client.emit(product="orders.actions", event={...})

if product.supports_subscribe:
    # Can receive events from this product
    for task in client.agent(pool="orders.processors"):
        ...

if product.supports_fetch:
    # Can fetch context from this product
    ctx = client.context.fetch(view="order_v2", ...)
```

### Discovering Products

```python
# List all products
products = catalog.list_products()

# Filter by domain
order_products = catalog.list_products(domain="orders")

# Filter by capability
emittable = catalog.list_products(capability="emit")

# Inspect a product
product = catalog.get_product("orders.events")
print(f"Name: {product.name}")
print(f"Owner: {product.owner}")
print(f"Version: {product.version}")
print(f"Description: {product.description}")
```

### Products vs Views

| Products | Views |
|----------|-------|
| Organizational unit | Access shape |
| Contains multiple views | Defines one shape |
| Owns the data | Presents the data |
| Versioned independently | Version tied to product |

A product might expose multiple views for different purposes:

```
Product: customer-data
├── View: customer_basic_v2 (for general access)
├── View: customer_full_v2 (for admin access)
└── View: customer_analytics_v1 (for aggregation)
```

## Schema and Types

### Schema Information

Every context bundle includes schema information:

```python
ctx = client.context.fetch(...)

# Schema metadata
print(ctx.schema.view)      # View name
print(ctx.schema.version)   # Schema version

# Field details
for name, field in ctx.schema.fields.items():
    print(f"Field: {name}")
    print(f"  Type: {field.data_type}")
    print(f"  Sensitivity: {field.sensitivity}")
    print(f"  Semantic type: {field.semantic_type}")
    print(f"  Masked: {field.is_masked}")
```

### Sensitivity Levels

Fields are classified by sensitivity:

| Level | Description | Example |
|-------|-------------|---------|
| `public` | Public information | Company name |
| `internal` | Internal only | Employee ID |
| `confidential` | Sensitive business data | Revenue figures |
| `restricted` | PII, PHI, financial | SSN, medical records |
| `privileged` | Requires explicit consent | Credit reports |

### Masking Types

When fields are masked, the type is indicated:

| Type | Description |
|------|-------------|
| `redacted` | Replaced with placeholder |
| `hashed` | Replaced with hash |
| `truncated` | Partially shown |
| `generalized` | Made less specific (zip → region) |
| `noise_added` | Statistical noise added |
| `omitted` | Field not included |

## Practical Patterns

### Checking for Masked Data

```python
ctx = client.context.fetch(...)

# Before using sensitive fields
if ctx.is_field_masked("customer_email"):
    # Handle masked case
    print("Email not available for this purpose")
else:
    send_notification(ctx["customer_email"])
```

### Purpose-Aware Logic

```python
def process_case(ctx):
    """Process based on what's available."""
    
    # Always available
    case_id = ctx["case_id"]
    status = ctx["status"]
    
    # Check what we can see
    if not ctx.is_field_masked("customer_email"):
        # We have email access for this purpose
        notify_customer(ctx["customer_email"])
    
    if "internal_notes" in ctx.data:
        # This field exists in this view
        review_notes(ctx["internal_notes"])
```

### Multi-Purpose Access

```python
# Same data, different purposes

# For general support
support_ctx = client.context.fetch(
    view="customer_v2",
    keys={"id": "123"},
    purpose="support_assist"
)
# May have email masked

# For verification (higher privilege)
verify_ctx = client.context.fetch(
    view="customer_v2", 
    keys={"id": "123"},
    purpose="identity_verification"
)
# May have email visible
```

## Anti-Patterns to Avoid

### Don't Query Like SQL

```python
# BAD: Trying to use SDK like SQL
ctx = client.context.fetch(
    view="customers",
    keys={"status": "active"},  # This is not a filter!
    purpose="..."
)
```

Views are not queryable. Keys identify a specific instance, not filter criteria.

### Don't Expect All Fields

```python
# BAD: Assuming fields are always present
email = ctx["customer_email"]  # Might be masked or omitted!

# GOOD: Check first
email = ctx.get("customer_email")
if email and not ctx.is_field_masked("customer_email"):
    use_email(email)
```

### Don't Ignore Provenance

```python
# BAD: Ignoring where data came from
data = ctx.data
process(data)

# GOOD: Consider provenance for audit
if "legacy_system" in ctx.provenance.source_systems:
    log_legacy_access(ctx.provenance)
process(ctx.data)
```

## Summary

- **Views** are logical shapes of data for specific purposes
- **Products** are governed, discoverable units that own data
- **Schema** tells you about types and sensitivity
- **Masking** protects sensitive data per policy
- Always check what you received — don't assume

See [Policy, Provenance and Audit](./06-policy-provenance-and-audit.md) for more on governance.

