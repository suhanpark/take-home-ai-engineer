from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re

from dateutil import parser as date_parser


VIN_TRANSLITERATION = {
    **{str(value): value for value in range(10)},
    "A": 1,
    "B": 2,
    "C": 3,
    "D": 4,
    "E": 5,
    "F": 6,
    "G": 7,
    "H": 8,
    "J": 1,
    "K": 2,
    "L": 3,
    "M": 4,
    "N": 5,
    "P": 7,
    "R": 9,
    "S": 2,
    "T": 3,
    "U": 4,
    "V": 5,
    "W": 6,
    "X": 7,
    "Y": 8,
    "Z": 9,
}
VIN_WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
FORBIDDEN_VIN_CHARS = {"I", "O", "Q"}
MONEY_NONE_MARKERS = {"", "n/a", "na", "none", "pending", "tbd", "unknown"}


@dataclass(frozen=True)
class ValidationResult:
    """Standard validation response."""

    ok: bool
    normalized: str | None = None
    reason: str | None = None


@dataclass(frozen=True)
class DateParseResult:
    """Result of parsing a date string."""

    value: date | None
    iso_value: str | None
    reason: str | None = None


@dataclass(frozen=True)
class MoneyParseResult:
    """Result of parsing a money string."""

    value: Decimal | None
    normalized: str | None
    reason: str | None = None


def validate_vin(
    vin: str | None,
    *,
    enforce_check_digit: bool = False,
) -> ValidationResult:
    """Validate a VIN using format checks and optional ISO 3779 check-digit rules."""
    if vin is None:
        return ValidationResult(ok=False, reason="missing VIN")

    normalized = re.sub(r"[^A-Za-z0-9]", "", vin).upper()
    if len(normalized) != 17:
        return ValidationResult(
            ok=False,
            normalized=normalized,
            reason=f"length {len(normalized)}, expected 17",
        )
    bad_chars = sorted(set(normalized).intersection(FORBIDDEN_VIN_CHARS))
    if bad_chars:
        return ValidationResult(
            ok=False,
            normalized=normalized,
            reason=f"contains forbidden VIN characters: {', '.join(bad_chars)}",
        )

    if enforce_check_digit:
        try:
            total = sum(
                VIN_TRANSLITERATION[char] * weight
                for char, weight in zip(normalized, VIN_WEIGHTS, strict=True)
            )
        except KeyError as exc:
            return ValidationResult(
                ok=False,
                normalized=normalized,
                reason=f"invalid VIN character: {exc.args[0]}",
            )

        expected = "X" if total % 11 == 10 else str(total % 11)
        actual = normalized[8]
        if actual != expected:
            return ValidationResult(
                ok=False,
                normalized=normalized,
                reason=f"invalid check digit {actual}, expected {expected}",
            )
    return ValidationResult(ok=True, normalized=normalized)


def parse_date(value: str | None) -> DateParseResult:
    """Parse free-form dates and normalize them to ISO strings."""
    if value is None or not value.strip():
        return DateParseResult(value=None, iso_value=None, reason="missing date")

    try:
        parsed = date_parser.parse(value, fuzzy=True, default=datetime(2026, 1, 1))
    except (OverflowError, TypeError, ValueError) as exc:
        return DateParseResult(value=None, iso_value=None, reason=str(exc))

    normalized = parsed.date()
    return DateParseResult(value=normalized, iso_value=normalized.isoformat())


def parse_money(value: str | None) -> MoneyParseResult:
    """Parse money values while surfacing non-numeric placeholders."""
    if value is None:
        return MoneyParseResult(value=None, normalized=None, reason="missing amount")

    cleaned = value.strip()
    if not cleaned:
        return MoneyParseResult(value=None, normalized=None, reason="missing amount")

    lowered = cleaned.lower()
    normalized_marker = re.sub(r"\s+", " ", lowered)
    if re.fullmatch(r"(tbd(?:\s*-\s*pending)?|n/?a|none|pending|unknown)", normalized_marker):
        return MoneyParseResult(
            value=None,
            normalized=None,
            reason=f"non-numeric value: {cleaned}",
        )

    negative = cleaned.startswith("(") and cleaned.endswith(")")
    numeric = re.sub(r"[^0-9.]", "", cleaned)
    try:
        parsed = Decimal(numeric)
    except InvalidOperation:
        return MoneyParseResult(
            value=None,
            normalized=None,
            reason=f"unable to parse money value: {cleaned}",
        )

    if negative:
        parsed = -parsed
    return MoneyParseResult(value=parsed, normalized=f"{parsed:.2f}")
