# Transport and Wire Protocol

This document describes the transport layer and wire protocol used by the reDB SDK to communicate with the mesh.

> **⚠️ Pre-production Notice**: The current gRPC-based transport described in this
> document is a **development placeholder**. Before production release, this will be
> replaced with the **reDB Data Mesh protocol**, which provides:
>
> - Mesh-native communication optimized for context delivery
> - Built-in governance enforcement at the wire level
> - Enhanced streaming with backpressure and flow control
> - Native support for multi-region mesh topologies
>
> The public SDK API (`RedbClient`, `context.fetch`, `emit`, `agent`, etc.) will
> remain unchanged. Only the internal transport implementation will be replaced.

## Overview

The SDK communicates with the reDB mesh using:
- **Protocol**: gRPC over HTTP/2
- **Serialization**: Protocol Buffers
- **Security**: TLS with optional mTLS

The transport layer is internal to the SDK — users interact with higher-level abstractions.

## gRPC Services

The mesh exposes several gRPC services:

### ContextService

Handles context operations:

```protobuf
service ContextService {
  rpc FetchContext(FetchContextRequest) returns (FetchContextResponse);
  rpc WatchContext(WatchContextRequest) returns (stream ContextUpdate);
}
```

### StreamService

Handles event streaming:

```protobuf
service StreamService {
  rpc Subscribe(SubscribeRequest) returns (stream AgentTask);
  rpc Acknowledge(AcknowledgeRequest) returns (AcknowledgeResponse);
  rpc Reject(RejectRequest) returns (RejectResponse);
  rpc Emit(EmitRequest) returns (EmitResponse);
}
```

### IdentityService

Handles registration:

```protobuf
service IdentityService {
  rpc RegisterInstance(RegisterInstanceRequest) returns (RegisterInstanceResponse);
  rpc DeregisterInstance(DeregisterInstanceRequest) returns (DeregisterInstanceResponse);
  rpc Heartbeat(HeartbeatRequest) returns (HeartbeatResponse);
}
```

### ProductService

Handles catalog operations:

```protobuf
service ProductService {
  rpc ListProducts(ListProductsRequest) returns (ListProductsResponse);
  rpc GetProduct(GetProductRequest) returns (GetProductResponse);
}
```

## Connection Configuration

### Basic Connection

```python
from redb import RedbClient

client = RedbClient.connect(
    mesh_url="redb://mesh.example.com:9090"
)
```

### URL Schemes

| Scheme | Description |
|--------|-------------|
| `redb://` | Insecure gRPC (development) |
| `redbs://` | Secure gRPC with TLS |
| `grpc://` | Alias for redb:// |
| `grpcs://` | Alias for redbs:// |

### TLS Configuration

```python
from redb import RedbConfig
from redb.config import TlsConfig

config = RedbConfig(
    mesh_url="redbs://mesh.example.com:9090",
    tls=TlsConfig(
        enabled=True,
        ca_cert_path="/path/to/ca.pem",
        verify_server=True,
    )
)

client = RedbClient.connect(config=config)
```

### mTLS Configuration

```python
tls = TlsConfig(
    enabled=True,
    ca_cert_path="/path/to/ca.pem",
    client_cert_path="/path/to/client.pem",
    client_key_path="/path/to/client.key",
)
```

## Retry and Backoff

### Default Retry Configuration

```python
from redb.config import RetryConfig

retry = RetryConfig(
    max_attempts=3,
    initial_backoff_ms=100,
    max_backoff_ms=10000,
    backoff_multiplier=2.0,
)
```

### Retry Behavior

| Scenario | Behavior |
|----------|----------|
| Network timeout | Retry with backoff |
| Server unavailable | Retry with backoff |
| Rate limited | Retry with server-specified delay |
| Invalid request | No retry (immediate failure) |
| Policy violation | No retry (immediate failure) |

### Custom Retry

```python
config = RedbConfig(
    mesh_url="redb://localhost:9090",
    retry=RetryConfig(
        max_attempts=5,
        initial_backoff_ms=50,
        max_backoff_ms=5000,
    )
)
```

## Interceptors

The SDK uses interceptors to modify requests:

### Authentication

```python
# Handled automatically
# SDK attaches identity token to every request
metadata["authorization"] = f"Bearer {token}"
```

### Tracing

```python
# Trace context propagated automatically
metadata["x-trace-id"] = trace_id
metadata["x-span-id"] = span_id
```

### Logging

```python
# Request/response logging (when enabled)
logger.debug(f"Request: {method} {request}")
logger.debug(f"Response: {response}")
```

## Wire Format

### Request/Response Pattern

```
Client                           Mesh
  |                                |
  |-- FetchContextRequest -------->|
  |                                |
  |<--- FetchContextResponse ------|
  |                                |
```

### Streaming Pattern

```
Client                           Mesh
  |                                |
  |-- SubscribeRequest ----------->|
  |                                |
  |<--- AgentTask ----------------|
  |<--- AgentTask ----------------|
  |                                |
  |-- AcknowledgeRequest --------->|
  |<--- AcknowledgeResponse ------|
  |                                |
```

### Message Format

Messages use Protocol Buffers:

```protobuf
message FetchContextRequest {
  string view = 1;
  map<string, string> keys = 2;
  string purpose = 3;
  // ...
}
```

Binary encoding:
```
Field 1: view = "customer_v2" (string)
Field 2: keys = {"id": "123"} (map)
Field 3: purpose = "support" (string)
```

## Timeouts

### Default Timeouts

| Operation | Default Timeout |
|-----------|----------------|
| Connect | 10 seconds |
| FetchContext | 30 seconds |
| Emit | 10 seconds |
| Subscribe | No timeout (streaming) |

### Custom Timeouts

```python
config = RedbConfig(
    mesh_url="redb://localhost:9090",
    timeout_ms=60000,  # 60 seconds
)

# Per-request timeout
ctx = client.context.fetch(
    view="...",
    keys={...},
    purpose="...",
    timeout_ms=5000,  # Override for this request
)
```

## Health Checking

### Mesh Health

```python
# Check if connection is healthy
if client.is_connected:
    print("Connected to mesh")
```

### Automatic Reconnection

The SDK automatically reconnects on transient failures:

1. Connection lost
2. SDK detects via failed request
3. Automatic reconnection attempt
4. Retry with exponential backoff
5. Re-register instance

## Proto Definitions

Proto files are in the `proto/` directory:

```
proto/
├── redb_context.proto    # Context operations
├── redb_products.proto   # Product catalog
├── redb_streams.proto    # Event streaming
└── redb_identity.proto   # Identity/registration
```

### Generating Stubs

To regenerate Python stubs from proto files:

```bash
python -m grpc_tools.protoc \
    -I proto/ \
    --python_out=src/redb/transport/grpc/stubs \
    --grpc_python_out=src/redb/transport/grpc/stubs \
    proto/*.proto
```

## Debugging

### Enable Debug Logging

```python
import logging

logging.getLogger("redb.transport").setLevel(logging.DEBUG)
```

### Inspect Wire Traffic

For development, you can enable request logging:

```python
# Not recommended for production
client = RedbClient.connect(
    mesh_url="redb://localhost:9090",
    debug=True,  # Log all wire traffic
)
```

### gRPC Reflection

The mesh supports gRPC reflection for debugging:

```bash
grpcurl -plaintext localhost:9090 list
grpcurl -plaintext localhost:9090 describe redb.context.v1.ContextService
```

## Performance Considerations

### Connection Pooling

The SDK maintains a pool of connections:

```python
# Connections are reused across requests
# No need to manage connections manually
```

### Request Batching

For high-throughput scenarios, batch emissions:

```python
# Batch emit is more efficient
client._emitter.emit_batch(
    product="events",
    events=[event1, event2, event3]
)
```

### Streaming vs Request/Response

| Pattern | Use When |
|---------|----------|
| Request/Response | One-off context fetches |
| Streaming | Event-driven processing |

## Summary

| Aspect | Details |
|--------|---------|
| Protocol | gRPC over HTTP/2 |
| Serialization | Protocol Buffers |
| Security | TLS, optional mTLS |
| Retry | Exponential backoff |
| Timeouts | Configurable per-operation |

The transport layer is designed to be invisible — you work with high-level SDK primitives while the SDK handles all wire protocol details.

