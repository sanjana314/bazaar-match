"""Synthetic Indian C2C marketplace data.

Lets anyone develop, test and benchmark without access to private marketplace
data. The generator deliberately injects real-world mess: Hinglish titles,
reposted duplicates, typo'd prices and city-level supply imbalances.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

import pandas as pd

CITIES = [
    "Mumbai",
    "Delhi",
    "Bengaluru",
    "Hyderabad",
    "Pune",
    "Chennai",
    "Kolkata",
    "Jaipur",
    "Lucknow",
    "Indore",
]

# category -> list of (title template, base price INR)
CATALOG: dict[str, list[tuple[str, int]]] = {
    "phones": [
        ("iPhone 13 {st}GB", 38000),
        ("iPhone 12 {st}GB", 28000),
        ("Redmi Note 12 Pro 5G {st}GB", 14000),
        ("Samsung Galaxy S21 {st}GB", 24000),
        ("OnePlus Nord CE 3 {st}GB", 16000),
        ("Realme Narzo 60 {st}GB", 10000),
    ],
    "laptops": [
        ("MacBook Air M1 {st}GB", 52000),
        ("Dell Inspiron 15 i5 {st}GB SSD", 32000),
        ("HP Pavilion i5 {st}GB SSD", 30000),
        ("Lenovo IdeaPad Slim 3 {st}GB", 26000),
    ],
    "bikes": [
        ("Honda Activa 6G", 55000),
        ("Royal Enfield Classic 350", 135000),
        ("Bajaj Pulsar 150", 60000),
        ("Hero Splendor Plus", 45000),
        ("TVS Jupiter", 50000),
    ],
    "furniture": [
        ("Godrej steel almirah", 7000),
        ("3 seater sofa set", 9000),
        ("Study table with chair", 3000),
        ("Queen size bed with mattress", 12000),
    ],
    "appliances": [
        ("Whirlpool fridge 265L", 11000),
        ("LG washing machine 7kg", 12000),
        ("Samsung 43 inch smart TV", 18000),
        ("Voltas 1.5 ton AC", 20000),
    ],
}
STORAGE = {"phones": [64, 128, 256], "laptops": [256, 512]}

CONDITION_PHRASES = {
    "new": ["sealed pack", "bilkul naya", "unused"],
    "like-new": ["mint condition", "excellent condition", "ekdum mint"],
    "used": ["1 saal purana", "used, working", "good condition, 2 saal purana"],
    "for-parts": ["screen tuta hai", "damaged, for parts"],
}
CONDITION_PRICE = {"new": 1.15, "like-new": 1.0, "used": 0.8, "for-parts": 0.35}
SUFFIXES = ["", " with bill", " with box", " urgent sale", " price fix", " dabba bill ke saath"]

# Relative demand vs supply per category (creates imbalances to discover).
DEMAND_SKEW = {"phones": 2.5, "laptops": 1.8, "bikes": 1.2, "furniture": 0.6, "appliances": 0.9}


def _title(rng: random.Random, category: str) -> tuple[str, int, str]:
    template, base = rng.choice(CATALOG[category])
    st = rng.choice(STORAGE[category]) if "{st}" in template else None
    name = template.format(st=st) if st else template
    cond = rng.choices(list(CONDITION_PHRASES), weights=[1, 3, 5, 1])[0]
    phrase = rng.choice(CONDITION_PHRASES[cond])
    title = f"{name} {phrase}{rng.choice(SUFFIXES)}"
    if rng.random() < 0.3:
        title = title.lower()
    price = base * CONDITION_PRICE[cond] * rng.uniform(0.85, 1.15)
    if st and st >= 256:
        price *= 1.1
    return title, int(round(price, -2)), cond


def generate_listings(
    n: int = 1000,
    *,
    seed: int = 42,
    duplicate_rate: float = 0.08,
    bad_price_rate: float = 0.02,
    start: datetime = datetime(2026, 1, 1),
    days: int = 90,
) -> pd.DataFrame:
    """Generate ``n`` listings (plus injected duplicates)."""
    rng = random.Random(seed)
    city_weights = [rng.uniform(0.3, 1.5) for _ in CITIES]
    rows = []
    for i in range(n):
        cat = rng.choice(list(CATALOG))
        title, price, cond = _title(rng, cat)
        if rng.random() < bad_price_rate:
            price = rng.choice([1, 99999, price * 10])
        created = start + timedelta(days=rng.uniform(0, days))
        sold_p = 0.25 * DEMAND_SKEW[cat]
        sold_at = (
            created + timedelta(days=rng.expovariate(1 / 7))
            if rng.random() < min(sold_p, 0.9)
            else pd.NaT
        )
        rows.append(
            {
                "listing_id": f"L{i:06d}",
                "seller_id": f"S{rng.randint(0, n // 3):05d}",
                "title": title,
                "category": cat,
                "city": rng.choices(CITIES, weights=city_weights)[0],
                "price": price,
                "condition": cond,
                "created_at": created,
                "sold_at": sold_at,
            }
        )
    # Inject reposts: same seller, same city, slightly edited title & price.
    for _ in range(int(n * duplicate_rate)):
        src = dict(rng.choice(rows[:n]))
        src["listing_id"] = f"L{len(rows):06d}"
        src["title"] = src["title"] + rng.choice([" !!", " - urgent", " best price", ""])
        src["price"] = int(src["price"] * rng.uniform(0.95, 1.0))
        src["created_at"] = src["created_at"] + timedelta(days=rng.uniform(1, 10))
        src["sold_at"] = pd.NaT
        rows.append(src)
    df = pd.DataFrame(rows)
    df["created_at"] = pd.to_datetime(df["created_at"])
    df["sold_at"] = pd.to_datetime(df["sold_at"])
    return df


def generate_searches(
    n: int = 3000,
    *,
    seed: int = 7,
    start: datetime = datetime(2026, 1, 1),
    days: int = 90,
) -> pd.DataFrame:
    """Generate buyer search queries with category-level demand skew."""
    rng = random.Random(seed)
    cats = list(CATALOG)
    weights = [DEMAND_SKEW[c] for c in cats]
    budgets = ["", " under {b}k", " below {b}k", " {b}k tak"]
    extra_queries = {  # demand with little/no supply -> zero-result searches
        "phones": ["iphone 15 pro", "pixel 8", "nothing phone 2"],
        "laptops": ["gaming laptop rtx 4060", "macbook pro m3"],
        "bikes": ["ather 450x", "ola s1 pro"],
        "furniture": ["recliner sofa"],
        "appliances": ["dishwasher bosch"],
    }
    rows = []
    for _ in range(n):
        cat = rng.choices(cats, weights=weights)[0]
        if rng.random() < 0.15:
            q = rng.choice(extra_queries[cat])
        else:
            template, base = rng.choice(CATALOG[cat])
            words = template.replace(" {st}GB", "").replace(" SSD", "").split()
            q = " ".join(words[: rng.randint(2, len(words))]) if len(words) > 2 else " ".join(words)
            if "{st}" in template and rng.random() < 0.4:
                q += f" {rng.choice(STORAGE[cat])}gb"
            b = max(1, int(base * rng.uniform(0.7, 1.1) / 1000))
            q += rng.choice(budgets).format(b=b)
        rows.append(
            {
                "query": q.lower() if rng.random() < 0.8 else q,
                "city": rng.choice(CITIES),
                "ts": start + timedelta(days=rng.uniform(0, days)),
            }
        )
    return pd.DataFrame(rows)
