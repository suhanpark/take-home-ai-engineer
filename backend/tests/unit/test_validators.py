from __future__ import annotations

from decimal import Decimal

from backend.tools.validators import parse_date, parse_money, validate_vin


def test_validate_vin_accepts_known_good_value() -> None:
    result = validate_vin("3FADP4BJ7EM207685")

    assert result.ok is True
    assert result.normalized == "3FADP4BJ7EM207685"


def test_validate_vin_rejects_short_value() -> None:
    result = validate_vin("5YJ3E1EA7K")

    assert result.ok is False
    assert result.reason == "length 10, expected 17"


def test_parse_date_normalizes_common_formats() -> None:
    expected = "2026-03-22"

    assert parse_date("03/22/2026").iso_value == expected
    assert parse_date("March 22nd, 2026").iso_value == expected
    assert parse_date("2026-03-22").iso_value == expected


def test_parse_money_handles_numeric_and_placeholder_values() -> None:
    parsed = parse_money("$27,650.00")
    assert parsed.value == Decimal("27650.00")
    assert parsed.normalized == "27650.00"

    placeholder = parse_money("TBD - pending")
    assert placeholder.value is None
    assert placeholder.reason == "non-numeric value: TBD - pending"
