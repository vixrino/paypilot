"""IBAN helpers (ISO 13616 mod-97 check)."""

from __future__ import annotations

import re

IBAN_LENGTHS = {"FR": 27, "DE": 22, "ES": 24, "IT": 27, "BE": 16, "NL": 18, "PT": 25, "LU": 20, "MC": 27}


def normalize_iban(iban: str) -> str:
    return re.sub(r"\s+", "", str(iban or "")).upper()


def _numeric(text: str) -> int:
    return int("".join(str(int(ch, 36)) for ch in text))


def is_valid_iban(iban: str) -> bool:
    value = normalize_iban(iban)
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}", value):
        return False
    expected = IBAN_LENGTHS.get(value[:2])
    if expected and len(value) != expected:
        return False
    return _numeric(value[4:] + value[:4]) % 97 == 1


def make_iban(country: str, bban: str) -> str:
    """Build a checksum-valid IBAN from a country code and BBAN (used for synthetic data)."""
    check = 98 - _numeric(bban + country + "00") % 97
    return f"{country}{check:02d}{bban}"


def mask_iban(iban: str) -> str:
    value = normalize_iban(iban)
    return value[:4] + " **** **** " + value[-4:] if len(value) > 8 else value
