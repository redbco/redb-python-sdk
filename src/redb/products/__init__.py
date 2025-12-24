"""
reDB products module.

Data Products are the published interfaces in the reDB mesh.
They represent governed, discoverable units of data that can be:
    - Consumed via context views
    - Emitted to via actions/facts
    - Subscribed to for events

Products are NOT tables or databases. They are logical contracts
that define what data is available and how it can be accessed.

This module provides:
    - DataProduct: Represents a data product in the catalog
    - ProductCatalog: Discovery and inspection of available products
    - ProductSchema: Schema definitions for products
"""

from redb.products.catalog import DataProduct, ProductCatalog
from redb.products.schema import ProductSchema

__all__ = [
    "DataProduct",
    "ProductCatalog",
    "ProductSchema",
]

