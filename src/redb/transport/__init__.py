"""
reDB transport module.

The transport layer handles communication with the reDB mesh.
Currently supports gRPC as the primary transport protocol.

The transport layer is internal to the SDK — users interact
with higher-level abstractions (client, context, streams).

This module provides:
    - Channel: Connection management
    - gRPC: gRPC-specific implementation

.. note::
    **Pre-production placeholder**: The current gRPC transport implementation
    is a structural placeholder. Before production, this will be replaced with
    the reDB Data Mesh protocol, which provides optimized mesh-native
    communication, built-in governance enforcement, and enhanced streaming
    capabilities. The public SDK API will remain unchanged.
"""

from redb.transport.channel import Channel, ChannelState

__all__ = [
    "Channel",
    "ChannelState",
]

