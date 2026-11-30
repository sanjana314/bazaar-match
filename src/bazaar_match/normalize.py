"""Normalise noisy, mixed-language (English / Hinglish) marketplace listing text.

Indian C2C listings are messy: "iphone 13 128gb bilkul naya, 1 saal purana",
"Redmi note 12 PRO+ 5g ₹15k fix price". This module turns them into clean,
comparable tokens and pulls out structured attributes (brand, storage,
condition, price).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Common Hinglish / romanised-Hindi words seen in listings -> canonical English.
HINGLISH_MAP: dict[str, str] = {
    "naya": "new",
    "nayi": "new",
    "bilkul": "",
    "ekdum": "",
    "purana": "used",
    "purani": "used",
    "saal": "year",
    "sal": "year",
    "mahina": "month",
    "mahine": "month",
    "chalu": "working",
    "kharab": "damaged",
    "tuta": "broken",
    "tuti": "broken",
    "sasta": "cheap",
    "bechna": "sell",
    "becho": "sell",
    "chahiye": "wanted",
    "ke": "",
    "ka": "",
    "ki": "",
    "hai": "",
    "aur": "and",
    "sath": "with",
    "saath": "with",
    "bina": "without",
    "dabba": "box",
    "bill": "bill",
}

STOPWORDS: set[str] = {
    "a",
    "an",
    "the",
    "for",
    "with",
    "and",
    "in",
    "on",
    "of",
    "to",
    "is",
    "sale",
    "sell",
    "selling",
    "urgent",
    "fix",
    "fixed",
    "price",
    "only",
    "condition",
    "good",
    "best",
    "very",
    "call",
    "contact",
    "me",
    "dm",
}

# Brand aliases. Extend via `register_brand` – contributions welcome!
BRAND_ALIASES: dict[str, str] = {
    "apple": "apple",
    "iphone": "apple",
    "ipad": "apple",
    "macbook": "apple",
    "samsung": "samsung",
    "galaxy": "samsung",
    "xiaomi": "xiaomi",
    "redmi": "xiaomi",
    "mi": "xiaomi",
    "poco": "xiaomi",
    "oneplus": "oneplus",
    "realme": "realme",
    "oppo": "oppo",
    "vivo": "vivo",
    "iqoo": "vivo",
    "motorola": "motorola",
    "moto": "motorola",
    "nokia": "nokia",
    "google": "google",
    "pixel": "google",
    "hp": "hp",
    "dell": "dell",
    "lenovo": "lenovo",
    "asus": "asus",
    "acer": "acer",
    "sony": "sony",
    "lg": "lg",
    "boat": "boat",
    "jbl": "jbl",
    "honda": "honda",
    "hero": "hero",
    "bajaj": "bajaj",
    "tvs": "tvs",
    "royal": "royal-enfield",
    "enfield": "royal-enfield",
    "yamaha": "yamaha",
    "maruti": "maruti-suzuki",
    "suzuki": "maruti-suzuki",
    "hyundai": "hyundai",
    "tata": "tata",
    "mahindra": "mahindra",
    "godrej": "godrej",
    "whirlpool": "whirlpool",
}

CONDITION_WORDS: dict[str, str] = {
    "new": "new",
    "sealed": "new",
    "unused": "new",
    "unboxed": "like-new",
    "mint": "like-new",
    "excellent": "like-new",
    "used": "used",
    "working": "used",
    "second": "used",
    "secondhand": "used",
    "damaged": "for-parts",
    "broken": "for-parts",
    "dead": "for-parts",
}

_STORAGE_RE = re.compile(r"\b(\d{1,4})\s?(gb|tb)\b")
_RAM_RE = re.compile(r"\b(\d{1,2})\s?gb\s?ram\b|\bram\s?(\d{1,2})\s?gb\b")
_PRICE_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s?([\d,]+(?:\.\d+)?)\s?(k|lakh|lac|l)?\b"
    r"|\b([\d,]+(?:\.\d+)?)\s?(k|lakh|lac)\b",
    re.IGNORECASE,
)
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:\+)?")


@dataclass
class NormalizedListing:
    """Structured view of a single listing title/description."""

    raw: str
    text: str
    tokens: list[str]
    brand: str | None = None
    storage_gb: int | None = None
    ram_gb: int | None = None
    condition: str | None = None
    price_inr: float | None = None
    extra: dict[str, str] = field(default_factory=dict)


def register_brand(alias: str, canonical: str) -> None:
    """Add a brand alias at runtime (e.g. regional brands)."""
    BRAND_ALIASES[alias.lower()] = canonical.lower()


def clean_text(text: str) -> str:
    """Lower-case, strip accents/emoji, collapse whitespace."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = re.sub(r"[^\w\s₹+.,]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_price(text: str) -> float | None:
    """Parse Indian price expressions: '₹15k', 'Rs 1.2 lakh', '15,999', '45k'."""
    m = _PRICE_RE.search(text)
    if not m:
        return None
    number = m.group(1) or m.group(3)
    unit = (m.group(2) or m.group(4) or "").lower()
    value = float(number.replace(",", ""))
    if unit == "k":
        value *= 1_000
    elif unit in {"lakh", "lac", "l"}:
        value *= 100_000
    return value


def tokenize(text: str, *, drop_stopwords: bool = True) -> list[str]:
    """Tokenise and translate Hinglish words to canonical English."""
    out: list[str] = []
    for tok in _TOKEN_RE.findall(clean_text(text)):
        tok = HINGLISH_MAP.get(tok, tok)
        if not tok:
            continue
        if drop_stopwords and tok in STOPWORDS:
            continue
        out.append(tok)
    return out


def extract_brand(tokens: list[str]) -> str | None:
    for tok in tokens:
        if tok in BRAND_ALIASES:
            return BRAND_ALIASES[tok]
    return None


def extract_condition(tokens: list[str]) -> str | None:
    # Most severe condition wins ("used ... broken screen" -> for-parts).
    severity = ["for-parts", "used", "like-new", "new"]
    found = {CONDITION_WORDS[t] for t in tokens if t in CONDITION_WORDS}
    for level in severity:
        if level in found:
            return level
    return None


def normalize_listing(text: str) -> NormalizedListing:
    """Full normalisation pipeline for one listing string."""
    cleaned = clean_text(text)
    price = parse_price(cleaned)
    ram = None
    ram_m = _RAM_RE.search(cleaned)
    if ram_m:
        ram = int(ram_m.group(1) or ram_m.group(2))
    without_ram = _RAM_RE.sub(" ", cleaned)
    storage = None
    st_m = _STORAGE_RE.search(without_ram)
    if st_m:
        storage = int(st_m.group(1)) * (1024 if st_m.group(2) == "tb" else 1)
    # Remove price expressions before tokenising so '15k' is not a token.
    tokens = tokenize(_PRICE_RE.sub(" ", cleaned), drop_stopwords=True)
    return NormalizedListing(
        raw=text,
        text=" ".join(tokens),
        tokens=tokens,
        brand=extract_brand(tokens),
        storage_gb=storage,
        ram_gb=ram,
        condition=extract_condition(tokenize(cleaned, drop_stopwords=False)),
        price_inr=price,
    )
