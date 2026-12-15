from app.utils.validators import validate_non_negative_integer, validate_sku


def test_validate_sku_strips_whitespace() -> None:
    assert validate_sku(" SKU-001 ") == "SKU-001"


def test_validate_non_negative_integer_accepts_zero() -> None:
    assert validate_non_negative_integer(0, "quantity") == 0
