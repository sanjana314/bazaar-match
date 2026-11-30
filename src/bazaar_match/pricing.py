"""Robust price bands for second-hand listings.

C2C prices are noisy: typos (₹1,50,000 for a ₹15,000 phone), placeholder
prices (₹1, ₹99999) and "price on call". We drop outliers with Tukey fences
per segment, then report quantile bands sellers and buyers can trust.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd

DEFAULT_SEGMENT = ("category", "brand", "condition")


def _fences(s: pd.Series, k: float) -> tuple[float, float]:
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    return q1 - k * iqr, q3 + k * iqr


def flag_price_outliers(
    df: pd.DataFrame,
    *,
    by: Sequence[str] = DEFAULT_SEGMENT,
    price_col: str = "price",
    k: float = 1.5,
    min_price: float = 10.0,
) -> pd.Series:
    """Boolean Series: True where the price looks wrong for its segment."""
    by = [c for c in by if c in df.columns]
    price = df[price_col]
    out = price.isna() | (price < min_price)

    def _flag(group: pd.Series) -> pd.Series:
        valid = group.dropna()
        if len(valid) < 4:
            return pd.Series(False, index=group.index)
        lo, hi = _fences(valid, k)
        return (group < lo) | (group > hi)

    if by:
        seg = price.groupby([df[c] for c in by], dropna=False, group_keys=False).apply(_flag)
        seg = seg.reindex(df.index, fill_value=False)
    else:
        seg = _flag(price)
    return (out | seg.astype(bool)).rename("price_outlier")


def price_bands(
    df: pd.DataFrame,
    *,
    by: Sequence[str] = DEFAULT_SEGMENT,
    price_col: str = "price",
    min_count: int = 5,
    k: float = 1.5,
) -> pd.DataFrame:
    """Per-segment price bands after outlier removal.

    Returns columns: ``n, p10, p25, median, p75, p90`` indexed by ``by``.
    Segments with fewer than ``min_count`` clean listings are dropped.
    """
    by = [c for c in by if c in df.columns]
    clean = df.loc[~flag_price_outliers(df, by=by, price_col=price_col, k=k)]
    g = clean.groupby(by, dropna=False)[price_col]
    bands = pd.DataFrame(
        {
            "n": g.size(),
            "p10": g.quantile(0.10),
            "p25": g.quantile(0.25),
            "median": g.median(),
            "p75": g.quantile(0.75),
            "p90": g.quantile(0.90),
        }
    )
    return bands[bands["n"] >= min_count].round(0)


def suggest_price(
    listing: Mapping[str, Any],
    bands: pd.DataFrame,
) -> dict[str, float] | None:
    """Suggest a fair range for a new listing, backing off to coarser segments.

    E.g. if (phones, apple, like-new) has too little data, fall back to
    (phones, apple), then (phones,).
    """
    names = list(bands.index.names)
    for depth in range(len(names), 0, -1):
        key_names = names[:depth]
        key = tuple(listing.get(n) for n in key_names)
        if depth == len(names):
            sub = bands
        else:
            sub = bands.groupby(level=key_names).agg(
                n=("n", "sum"),
                p25=("p25", "median"),
                median=("median", "median"),
                p75=("p75", "median"),
            )
        lookup = key if len(key) > 1 else key[0]
        if lookup in sub.index:
            row = sub.loc[lookup]
            return {
                "low": float(row["p25"]),
                "fair": float(row["median"]),
                "high": float(row["p75"]),
                "based_on": int(row["n"]),
                "segment_depth": depth,
            }
    return None
