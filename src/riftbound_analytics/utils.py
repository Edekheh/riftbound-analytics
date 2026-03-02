from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Optional

from dateutil import parser as date_parser
from unidecode import unidecode


def normalize_player_name(name: str) -> str:
    if not name:
        return ""
    text = unidecode(name)
    text = unicodedata.normalize("NFKD", text)
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "", text)
    return text


def parse_int(value: str | None) -> Optional[int]:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9]", "", value)
    if not cleaned:
        return None
    return int(cleaned)


def parse_date(value: str | None) -> Optional[date]:
    if not value:
        return None
    try:
        return date_parser.parse(value, fuzzy=True).date()
    except (ValueError, TypeError, OverflowError):
        return None


def parse_record(record: str | None) -> tuple[Optional[int], Optional[int], Optional[int]]:
    if not record:
        return None, None, None
    match = re.search(r"(\d+)\s*-\s*(\d+)\s*-\s*(\d+)", record)
    if not match:
        return None, None, None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def placement_to_rank(placement: str | None) -> Optional[int]:
    if not placement:
        return None
    text = placement.strip().lower()
    direct = re.search(r"(\d+)", text)
    if not direct:
        return None
    value = int(direct.group(1))
    if text.startswith("top"):
        return value
    return value


def infer_champion(legend_name: str | None) -> Optional[str]:
    if not legend_name:
        return None

    text = legend_name.strip()
    if not text:
        return None

    lower = text.lower()
    if lower.startswith("best of "):
        return text.split()[-1].strip(" ,")

    if "," in text:
        return text.split(",", 1)[0].strip()

    words = re.findall(r"[A-Za-z']+", text)
    if not words:
        return None

    return words[0]
