#!/usr/bin/env python3
"""
Minimal example: Fetching context from the reDB mesh.

This example demonstrates the most basic operation: fetching
a context bundle and inspecting its contents.

This runs without network calls using mocked data.
"""

from datetime import datetime, timezone

from redb import RedbClient, ContextBundle
from redb.context.bundle import (
    FieldMetadata,
    MaskingType,
    Provenance,
    ProvenanceSource,
    SchemaInfo,
    SensitivityLevel,
)


def create_mock_context() -> ContextBundle:
    """Create a mock context bundle for demonstration."""
    schema = SchemaInfo(
        view="support_case_v3",
        version="3.2.0",
        fields={
            "case_id": FieldMetadata(
                name="case_id",
                data_type="string",
                sensitivity=SensitivityLevel.INTERNAL,
            ),
            "customer_name": FieldMetadata(
                name="customer_name",
                data_type="string",
                sensitivity=SensitivityLevel.INTERNAL,
            ),
            "customer_email": FieldMetadata(
                name="customer_email",
                data_type="string",
                sensitivity=SensitivityLevel.RESTRICTED,
                masking=MaskingType.REDACTED,
                masking_reason="Policy: support_assist does not allow email access",
                semantic_type="email",
            ),
            "status": FieldMetadata(
                name="status",
                data_type="string",
                sensitivity=SensitivityLevel.INTERNAL,
            ),
            "priority": FieldMetadata(
                name="priority",
                data_type="string",
                sensitivity=SensitivityLevel.INTERNAL,
            ),
            "created_at": FieldMetadata(
                name="created_at",
                data_type="timestamp",
                sensitivity=SensitivityLevel.INTERNAL,
            ),
        },
        description="Support case context for customer support agents",
    )

    provenance = Provenance(
        sources=[
            ProvenanceSource(
                system="zendesk",
                dataset="tickets",
                timestamp=datetime.now(timezone.utc),
                version="2024-01-15",
            ),
            ProvenanceSource(
                system="customer-db",
                dataset="customers",
                timestamp=datetime.now(timezone.utc),
            ),
        ],
        mesh_version="1.2.3",
        request_id="req-abc123",
        policies_applied=["pii_protection_v2", "support_access_v1"],
    )

    return ContextBundle(
        view="support_case_v3",
        keys={"case_id": "C-123"},
        purpose="support_assist",
        schema=schema,
        data={
            "case_id": "C-123",
            "customer_name": "Jane Doe",
            "customer_email": "[REDACTED]",  # Masked per policy
            "status": "open",
            "priority": "high",
            "created_at": "2024-01-15T10:30:00Z",
        },
        provenance=provenance,
        freshness_ms=150,
    )


def main() -> None:
    """Demonstrate fetching and inspecting context."""
    
    print("=" * 60)
    print("reDB SDK - Minimal Context Fetch Example")
    print("=" * 60)
    print()
    
    # In production, you would connect to the mesh:
    # client = RedbClient.connect(mesh_url="redb://localhost:9090")
    # ctx = client.context.fetch(
    #     view="support_case_v3",
    #     keys={"case_id": "C-123"},
    #     purpose="support_assist"
    # )
    
    # For this example, we use mock data
    print("Creating mock context bundle...")
    ctx = create_mock_context()
    print()
    
    # Basic information
    print("Context Bundle Overview")
    print("-" * 40)
    print(f"View: {ctx.view}")
    print(f"Keys: {ctx.keys}")
    print(f"Purpose: {ctx.purpose}")
    print(f"Snapshot time: {ctx.snapshot_time}")
    print(f"Freshness: {ctx.freshness_ms}ms")
    print()
    
    # Access data
    print("Data Fields")
    print("-" * 40)
    for field_name, value in ctx.data.items():
        print(f"  {field_name}: {value}")
    print()
    
    # Check schema and masking
    print("Schema Information")
    print("-" * 40)
    print(f"Schema version: {ctx.schema.version}")
    print()
    
    for field_name, metadata in ctx.schema.fields.items():
        status = ""
        if metadata.is_masked:
            status = f" [MASKED: {metadata.masking.value}]"
        elif metadata.is_sensitive:
            status = f" [sensitive: {metadata.sensitivity.value}]"
        print(f"  {field_name}: {metadata.data_type}{status}")
    print()
    
    # Check masked fields
    masked = ctx.schema.masked_fields
    if masked:
        print("Masked Fields")
        print("-" * 40)
        for field_name in masked:
            meta = ctx.schema.fields[field_name]
            print(f"  {field_name}: {meta.masking_reason}")
        print()
    
    # Check provenance
    print("Provenance")
    print("-" * 40)
    print(f"Request ID: {ctx.provenance.request_id}")
    print(f"Mesh version: {ctx.provenance.mesh_version}")
    print(f"Assembled at: {ctx.provenance.assembled_at}")
    print()
    print("Sources:")
    for source in ctx.provenance.sources:
        print(f"  - {source.system}/{source.dataset}")
    print()
    print("Policies applied:")
    for policy in ctx.provenance.policies_applied:
        print(f"  - {policy}")
    print()
    
    # Demonstrate safe data access
    print("Safe Data Access Patterns")
    print("-" * 40)
    
    # Direct access (know it exists)
    print(f"case_id: {ctx['case_id']}")
    
    # Safe access with default
    print(f"customer_name: {ctx.get('customer_name', 'Unknown')}")
    
    # Check before using sensitive fields
    if ctx.is_field_masked("customer_email"):
        print("customer_email: Not available (masked)")
    else:
        print(f"customer_email: {ctx['customer_email']}")
    
    print()
    print("=" * 60)
    print("Example complete!")
    print()
    print("Key takeaways:")
    print("  - Context bundles include data AND metadata")
    print("  - Masking is visible - you know what was hidden")
    print("  - Provenance tracks where data came from")
    print("  - Purpose-bound access enables governance")


if __name__ == "__main__":
    main()

