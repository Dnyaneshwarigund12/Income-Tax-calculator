"""Turn Indian salary wording into rupee amounts. Unknown phrases stay unresolved."""

from __future__ import annotations

import re
from decimal import Decimal

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

WORD_NUMBERS = {
    "saade baarah": Decimal("12.5"),
    "साढ़े बारह": Decimal("12.5"),
    "saade saat": Decimal("7.5"),
    "साढ़े सात": Decimal("7.5"),
    "साढे सात": Decimal("7.5"),
    "pandrah": Decimal("15"),
    "पंद्रह": Decimal("15"),
    "पन्द्रह": Decimal("15"),
    "baarah": Decimal("12"),
    "barah": Decimal("12"),
    "बारह": Decimal("12"),
    "pachas": Decimal("50"),
    "पचास": Decimal("50"),
    "chalis": Decimal("40"),
    "चालीस": Decimal("40"),
    "dedh": Decimal("1.5"),
    "डेढ़": Decimal("1.5"),
    "डेढ": Decimal("1.5"),
    "dhai": Decimal("2.5"),
    "ढाई": Decimal("2.5"),
    "nau": Decimal("9"),
    "नौ": Decimal("9"),
    "teen": Decimal("3"),
    "तीन": Decimal("3"),
    "saat": Decimal("7"),
    "सात": Decimal("7"),
}

UNIT = r"(crore|करोड़|lakh|lac|लाख|hazaar|hazar|हजार|हज़ार|k)"


def normalize_text(text: str) -> str:
    cleaned = text.translate(DEVANAGARI_DIGITS)
    cleaned = cleaned.replace("₹", " ")
    cleaned = re.sub(r"(?<=\d),(?=\d)", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def parse_amount(fragment: str) -> Decimal | None:
    """Parse the first amount in a short fragment. Later numbers are ignored."""
    text = normalize_text(fragment).lower()
    if not text:
        return None

    word_pattern = "|".join(re.escape(word) for word in sorted(WORD_NUMBERS, key=len, reverse=True))
    word_match = re.search(rf"({word_pattern})\s*{UNIT}?", text)
    digit_match = re.search(rf"(\d+(?:\.\d+)?)\s*{UNIT}?", text)

    candidates = []
    if word_match:
        candidates.append((word_match.start(), WORD_NUMBERS[word_match.group(1)], word_match.group(2)))
    if digit_match:
        candidates.append((digit_match.start(), Decimal(digit_match.group(1)), digit_match.group(2)))
    if not candidates:
        return None
    _, value, unit = min(candidates, key=lambda item: item[0])
    return _apply_unit(value, unit)


def monthly_to_annual(amount: Decimal, context: str) -> Decimal:
    lowered = context.lower()
    if any(token in lowered for token in ("month", "mahina", "monthly", "महीना", "per month", "a month")):
        return amount * Decimal("12")
    return amount


def _apply_unit(value: Decimal, unit: str | None) -> Decimal:
    unit = (unit or "").lower()
    if unit in {"crore", "करोड़"}:
        return value * Decimal("10000000")
    if unit in {"lakh", "lac", "लाख"}:
        return value * Decimal("100000")
    if unit in {"hazaar", "hazar", "हजार", "हज़ार", "k"}:
        return value * Decimal("1000")
    return value
