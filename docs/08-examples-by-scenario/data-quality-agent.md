# Data Quality Agent Example

This example shows how to build a data quality monitoring agent that validates data across sources using the reDB SDK.

## Scenario

A data quality agent that:
1. Monitors data products for quality issues
2. Fetches context to compare across sources
3. Identifies anomalies and inconsistencies
4. Emits quality events for tracking
5. Triggers alerts when thresholds exceeded

## Why NOT an ORM

An ORM approach would:
```python
# ORM Pattern (NOT reDB)
source1 = SourceA.query.filter(date=today)
source2 = SourceB.query.filter(date=today)
# Manual reconciliation across databases
for row in source1:
    match = source2.filter(key=row.key).first()
    if row.value != match.value:
        log_discrepancy(...)
```

Problems:
- Direct access to multiple databases
- No unified view of reconciliation context
- No provenance of compared values
- No governance on cross-source access

reDB approach:
```python
# reDB Pattern
ctx = client.context.fetch(
    view="reconciliation_context_v2",
    keys={"reconciliation_id": rec_id},
    purpose="data_quality_check"
)
# Unified view, sources tracked, governed access
```

## Complete Example

```python
#!/usr/bin/env python3
"""
Data Quality Agent using reDB SDK.

Monitors data products for quality issues by comparing
values across sources and emitting quality events.
"""

from datetime import datetime, timezone
from redb import RedbClient


def check_completeness(ctx) -> list[dict]:
    """Check for missing required fields."""
    issues = []
    
    required_fields = ctx.get("required_fields", [])
    actual_fields = ctx.get("present_fields", [])
    
    missing = set(required_fields) - set(actual_fields)
    if missing:
        issues.append({
            "type": "COMPLETENESS",
            "severity": "high",
            "message": f"Missing required fields: {missing}",
            "fields": list(missing),
        })
    
    return issues


def check_consistency(ctx) -> list[dict]:
    """Check for cross-source consistency."""
    issues = []
    
    # Compare values from different sources
    comparisons = ctx.get("cross_source_comparisons", [])
    
    for comp in comparisons:
        field = comp.get("field")
        source_a = comp.get("source_a_value")
        source_b = comp.get("source_b_value")
        
        if source_a != source_b:
            # Calculate discrepancy
            if isinstance(source_a, (int, float)) and isinstance(source_b, (int, float)):
                pct_diff = abs(source_a - source_b) / max(source_a, source_b, 1) * 100
                severity = "high" if pct_diff > 5 else "medium" if pct_diff > 1 else "low"
            else:
                pct_diff = None
                severity = "medium"
            
            issues.append({
                "type": "CONSISTENCY",
                "severity": severity,
                "message": f"Value mismatch for {field}",
                "field": field,
                "source_a": comp.get("source_a_name"),
                "source_a_value": source_a,
                "source_b": comp.get("source_b_name"),
                "source_b_value": source_b,
                "percentage_difference": pct_diff,
            })
    
    return issues


def check_freshness(ctx) -> list[dict]:
    """Check data freshness."""
    issues = []
    
    freshness_checks = ctx.get("freshness_checks", [])
    
    for check in freshness_checks:
        source = check.get("source")
        last_update = check.get("last_update_timestamp")
        max_age_hours = check.get("max_age_hours", 24)
        
        if last_update:
            age_hours = (datetime.now(timezone.utc) - datetime.fromisoformat(last_update)).total_seconds() / 3600
            
            if age_hours > max_age_hours:
                issues.append({
                    "type": "FRESHNESS",
                    "severity": "high" if age_hours > max_age_hours * 2 else "medium",
                    "message": f"Stale data from {source}",
                    "source": source,
                    "age_hours": round(age_hours, 1),
                    "threshold_hours": max_age_hours,
                })
    
    return issues


def check_anomalies(ctx) -> list[dict]:
    """Check for statistical anomalies."""
    issues = []
    
    metrics = ctx.get("metric_summaries", [])
    
    for metric in metrics:
        name = metric.get("name")
        current = metric.get("current_value")
        historical_avg = metric.get("historical_avg")
        historical_stddev = metric.get("historical_stddev", 0)
        
        if historical_stddev > 0:
            z_score = abs(current - historical_avg) / historical_stddev
            
            if z_score > 3:
                issues.append({
                    "type": "ANOMALY",
                    "severity": "high",
                    "message": f"Anomaly detected in {name}",
                    "metric": name,
                    "current_value": current,
                    "historical_avg": historical_avg,
                    "z_score": round(z_score, 2),
                })
            elif z_score > 2:
                issues.append({
                    "type": "ANOMALY",
                    "severity": "medium",
                    "message": f"Unusual value in {name}",
                    "metric": name,
                    "current_value": current,
                    "historical_avg": historical_avg,
                    "z_score": round(z_score, 2),
                })
    
    return issues


def main():
    # Connect to the mesh
    client = RedbClient.connect(
        mesh_url="redb://localhost:9090",
        tenant_id="acme-corp",
        app_id="data-quality-agent",
        environment="production",
    )
    
    print("Data Quality Agent started. Monitoring data products...")
    
    # Process quality check tasks
    for task in client.agent(pool="data.quality_checks", purpose="data_quality_check"):
        check_id = task.event.get("check_id")
        product = task.event.get("product")
        print(f"Running quality check: {check_id} for {product}")
        
        try:
            # Fetch quality check context
            ctx = task.context(view="data_quality_context_v2")
            
            # Track which sources we're checking
            print(f"  Sources: {ctx.provenance.source_systems}")
            
            # Run all checks
            all_issues = []
            all_issues.extend(check_completeness(ctx))
            all_issues.extend(check_consistency(ctx))
            all_issues.extend(check_freshness(ctx))
            all_issues.extend(check_anomalies(ctx))
            
            # Summarize
            high_severity = len([i for i in all_issues if i["severity"] == "high"])
            medium_severity = len([i for i in all_issues if i["severity"] == "medium"])
            
            print(f"  Issues found: {len(all_issues)} ({high_severity} high, {medium_severity} medium)")
            
            # Determine overall status
            if high_severity > 0:
                status = "CRITICAL"
            elif medium_severity > 0:
                status = "WARNING"
            elif all_issues:
                status = "MINOR_ISSUES"
            else:
                status = "HEALTHY"
            
            # Emit quality report
            client.emit(
                product="data.quality_events",
                event={
                    "check_id": check_id,
                    "product": product,
                    "status": status,
                    "issues_count": len(all_issues),
                    "high_severity_count": high_severity,
                    "medium_severity_count": medium_severity,
                    "issues": all_issues,
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                    "sources_checked": ctx.provenance.source_systems,
                },
                idempotency_key=f"quality-{check_id}"
            )
            
            # Emit alert if critical
            if status == "CRITICAL":
                client.emit(
                    product="alerts.data_quality",
                    event={
                        "alert_type": "CRITICAL_QUALITY_ISSUE",
                        "product": product,
                        "check_id": check_id,
                        "high_severity_issues": [i for i in all_issues if i["severity"] == "high"],
                    },
                    idempotency_key=f"alert-{check_id}"
                )
                print(f"  ALERT emitted for critical issues")
            
            task.ack()
            print(f"  Completed: {check_id}")
            
        except Exception as e:
            print(f"  Error in check {check_id}: {e}")
            task.reject(reason=str(e), retry=True)
    
    client.disconnect()


if __name__ == "__main__":
    main()
```

## Key Patterns Demonstrated

### 1. Cross-Source Comparison

```python
ctx = task.context(view="data_quality_context_v2")
comparisons = ctx.get("cross_source_comparisons", [])
```

The mesh aggregates data from multiple sources:
- Values to compare
- Source names for attribution
- Pre-joined for comparison

### 2. Provenance for Quality

```python
"sources_checked": ctx.provenance.source_systems,
```

Quality reports include which sources were checked:
- Audit trail of what was compared
- Identify which source has issues

### 3. Multiple Check Types

```python
all_issues.extend(check_completeness(ctx))
all_issues.extend(check_consistency(ctx))
all_issues.extend(check_freshness(ctx))
all_issues.extend(check_anomalies(ctx))
```

Modular checks that all use the same governed context.

### 4. Tiered Alerting

```python
if status == "CRITICAL":
    client.emit(
        product="alerts.data_quality",
        ...
    )
```

Emit to different products based on severity.

## View Definition (Mesh Side)

The `data_quality_context_v2` view might include:

```yaml
name: data_quality_context_v2
description: "Context for data quality checks"

fields:
  - name: check_id
    type: string
    key: true
  
  # Completeness
  - name: required_fields
    type: array
  - name: present_fields
    type: array
  
  # Cross-source comparisons
  - name: cross_source_comparisons
    type: array
    # Each item: {field, source_a_name, source_a_value, source_b_name, source_b_value}
  
  # Freshness
  - name: freshness_checks
    type: array
    # Each item: {source, last_update_timestamp, max_age_hours}
  
  # Anomaly detection
  - name: metric_summaries
    type: array
    # Each item: {name, current_value, historical_avg, historical_stddev}

allowed_purposes:
  - data_quality_check
  - quality_dashboard
```

## Scheduling Quality Checks

Quality checks can be triggered by:

1. **Schedule**: Mesh triggers checks on schedule
2. **Event**: Triggered when data products update
3. **Manual**: Triggered by operators

```yaml
# Mesh-side trigger configuration
triggers:
  - name: hourly_quality_check
    type: schedule
    schedule: "0 * * * *"  # Every hour
    pool: data.quality_checks
    payload:
      check_type: "scheduled"
  
  - name: post_load_check
    type: event
    event_types: ["data.load_completed"]
    pool: data.quality_checks
    payload:
      check_type: "post_load"
```

## What's Different from Traditional Approaches

| Traditional | reDB |
|-------------|------|
| Direct database access | Unified quality context |
| Manual cross-DB joins | Pre-joined comparisons |
| No source tracking | Full provenance |
| Custom alerting | Product-based alerting |
| Point-in-time only | Historical context available |

