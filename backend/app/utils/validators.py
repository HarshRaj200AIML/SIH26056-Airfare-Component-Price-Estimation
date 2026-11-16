"""Small helpers shared by schemas and services (no model logic lives here)."""

from __future__ import annotations

import math
import re
from typing import Any

STOP_LABELS: tuple[str, ...] = ("zero", "one", "two_or_more")

#: Phase 3 inference accepts these spellings; the API normalises to the canonical labels.
_STOP_ALIASES = {
    "zero": "zero",
    "0": "zero",
    "nonstop": "zero",
    "non-stop": "zero",
    "non_stop": "zero",
    "one": "one",
    "1": "one",
    "two_or_more": "two_or_more",
    "two or more": "two_or_more",
    "2": "two_or_more",
    "two+": "two_or_more",
    "2+": "two_or_more",
}

_SLOT_PATTERN = re.compile(r"^[A-Za-z_ ]{3,32}$")


def normalise_stops(value: Any) -> str:
    """Map user spellings onto the canonical stop labels used by the Phase 3 model."""
    key = str(value).strip().lower().replace("-", "_")
    key = re.sub(r"\s+", " ", key)
    if key in _STOP_ALIASES:
        return _STOP_ALIASES[key]
    key_underscored = key.replace(" ", "_")
    if key_underscored in _STOP_ALIASES:
        return _STOP_ALIASES[key_underscored]
    raise ValueError(f"stops must be one of {list(STOP_LABELS)}")


def normalise_cabin(value: Any) -> str:
    """Case/whitespace-insensitive cabin normalisation (Economy | Business)."""
    text = str(value).strip()
    if not text:
        raise ValueError("cabin must not be empty")
    return text[:1].upper() + text[1:].lower()


def normalise_slot(value: Any) -> str | None:
    """Normalise a day-part slot such as ``early morning`` -> ``Early_Morning``."""
    if value in (None, ""):
        return None
    text = str(value).strip()
    if not _SLOT_PATTERN.match(text):
        raise ValueError("slot values may only contain letters, spaces and underscores")
    return "_".join(word.capitalize() for word in text.replace("_", " ").split())


def ensure_finite(value: Any, field: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be a finite number")
    return number


def source_feature(encoded_name: str, features: list[str]) -> str:
    """Map an encoded column (``cat__airline_Vistara``) back to its input feature."""
    if encoded_name.startswith("num__"):
        return encoded_name.split("num__", 1)[1]
    if encoded_name.startswith("cat__"):
        rest = encoded_name.split("cat__", 1)[1]
        for feature in sorted(features, key=len, reverse=True):
            if rest.startswith(f"{feature}_"):
                return feature
        return rest
    return encoded_name


def humanise(feature: str) -> str:
    return feature.replace("_", " ").strip().capitalize()
