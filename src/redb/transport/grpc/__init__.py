"""
reDB gRPC transport.

gRPC implementation of the transport layer. Handles communication
with the reDB mesh using Protocol Buffers over HTTP/2.

This module provides:
    - GrpcClient: gRPC-specific client implementation
    - Interceptors: Request/response interceptors
    - Stubs: Generated protobuf stubs (placeholder)

.. warning::
    **Pre-production placeholder**: This gRPC transport is a temporary
    implementation for development and testing. Before production release,
    it will be replaced with the reDB Data Mesh protocol. The public SDK
    API (RedbClient, context.fetch, emit, agent, etc.) will remain stable.
"""

from redb.transport.grpc.client import GrpcClient
from redb.transport.grpc.interceptors import (
    AuthInterceptor,
    LoggingInterceptor,
    RetryInterceptor,
    TracingInterceptor,
)

__all__ = [
    "AuthInterceptor",
    "GrpcClient",
    "LoggingInterceptor",
    "RetryInterceptor",
    "TracingInterceptor",
]

