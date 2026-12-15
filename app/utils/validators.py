"""Input validation helpers used by inventory services and MCP tools."""


def validate_sku(sku: str) -> str:
    """Validate and normalize a product SKU."""
    normalized = sku.strip()
    if not normalized:
        raise ValueError("SKU must not be empty.")
    return normalized


def validate_non_negative_integer(value: int, field_name: str) -> int:
    """Validate an integer quantity or reorder level."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer.")
    return value
