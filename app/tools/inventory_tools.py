"""FastMCP tool definitions for inventory operations."""

import logging
from typing import Annotated

from fastmcp import FastMCP
from pydantic import BaseModel, Field

from app.services.inventory_service import (
    CreatedProduct,
    InventoryDatabaseError,
    InventoryService,
    ProductRecord,
    StockRecord,
)


logger = logging.getLogger("inventory.mcp")


class SearchProductsResult(BaseModel):
    """Structured response for product search."""

    success: bool
    message: str
    products: list[ProductRecord]


class StockStatusResult(BaseModel):
    """Structured response for stock lookup or update."""

    success: bool
    message: str
    stock: StockRecord | None = None


class AddProductResult(BaseModel):
    """Structured response for product creation."""

    success: bool
    message: str
    product: CreatedProduct | None = None


def _error_message(operation: str, error: Exception) -> str:
    logger.exception("%s failed", operation, exc_info=error)
    if isinstance(error, InventoryDatabaseError):
        return "A database error occurred while processing the request."
    return str(error)


def register_inventory_tools(mcp: FastMCP, service: InventoryService) -> None:
    """Register the four inventory tools on a FastMCP server."""

    @mcp.tool(
        description="Search product variants by text and optionally filter by an exact category name."
    )
    def search_products(
        query: Annotated[
            str,
            Field(description="Text to match against product name, SKU, variant, or description."),
        ] = "",
        category_name: Annotated[
            str | None,
            Field(description="Optional exact category filter, such as Electronics."),
        ] = None,
    ) -> SearchProductsResult:
        try:
            products = service.search_products(query=query, category_name=category_name)
            return SearchProductsResult(
                success=True,
                message=f"Found {len(products)} product variant(s).",
                products=products,
            )
        except (ValueError, InventoryDatabaseError) as error:
            return SearchProductsResult(
                success=False,
                message=_error_message("search_products", error),
                products=[],
            )

    @mcp.tool(
        description="Get the current quantity, reorder level, and availability state for one SKU."
    )
    def get_stock_status(
        sku: Annotated[str, Field(description="Exact product variant SKU to inspect.")],
    ) -> StockStatusResult:
        try:
            stock = service.get_stock_status(sku)
            return StockStatusResult(success=True, message="Stock status retrieved.", stock=stock)
        except (ValueError, InventoryDatabaseError) as error:
            return StockStatusResult(
                success=False,
                message=_error_message("get_stock_status", error),
            )

    @mcp.tool(
        description="Set the absolute on-hand quantity for one SKU; quantity must be zero or greater."
    )
    def update_stock(
        sku: Annotated[str, Field(description="Exact product variant SKU to update.")],
        quantity: Annotated[
            int,
            Field(ge=0, description="New absolute on-hand quantity; zero means out of stock."),
        ],
    ) -> StockStatusResult:
        try:
            stock = service.update_stock(sku, quantity)
            return StockStatusResult(success=True, message="Stock quantity updated.", stock=stock)
        except (ValueError, InventoryDatabaseError) as error:
            return StockStatusResult(
                success=False,
                message=_error_message("update_stock", error),
            )

    @mcp.tool(description="Create a product with one variant and its initial inventory record.")
    def add_product(
        category_name: Annotated[str, Field(description="Existing category name for the product.")],
        product_name: Annotated[str, Field(description="Human-readable product name.")],
        sku: Annotated[str, Field(description="Unique SKU for the new variant.")],
        variant_name: Annotated[
            str,
            Field(description="Variant label, such as Black or 1.7 Liter."),
        ],
        price: Annotated[float, Field(ge=0, description="Variant price; must be non-negative.")],
        quantity: Annotated[int, Field(ge=0, description="Initial quantity; must be non-negative.")],
        reorder_level: Annotated[
            int,
            Field(ge=0, description="Quantity threshold for low-stock status."),
        ],
        description: Annotated[
            str | None,
            Field(description="Optional product description."),
        ] = None,
    ) -> AddProductResult:
        try:
            product = service.add_product(
                category_name=category_name,
                product_name=product_name,
                description=description,
                sku=sku,
                variant_name=variant_name,
                price=price,
                quantity=quantity,
                reorder_level=reorder_level,
            )
            return AddProductResult(success=True, message="Product added.", product=product)
        except (ValueError, InventoryDatabaseError) as error:
            return AddProductResult(
                success=False,
                message=_error_message("add_product", error),
            )
