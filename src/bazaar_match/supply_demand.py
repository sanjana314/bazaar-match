"""Supply–demand gap metrics for marketplaces.

Given listings (supply) and buyer searches (demand), compute per segment
(e.g. category x city):

* ``active_listings`` – supply after de-duplication
* ``searches`` – demand
* ``zero_result_rate`` – share of searches that found no matching listing
* ``search_to_listing_ratio`` – demand pressure per unit of supply
* ``sell_through_rate`` and ``median_days_to_sell`` – liquidity (if sold data present)
* ``unmet_demand_share`` – share of *all* unmet searches that fall in this segment
* ``status`` – ``undersupplied`` / ``oversupplied`` / ``balanced``

These are the numbers a marketplace growth team uses to decide where to
acquire sellers, where to push buyers, and which categories to launch.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from .dedupe import find_duplicates
from .match import ListingIndex

#: Category assigned to searches that match no listing anywhere – pure unmet demand.
UNMATCHED = "_unmatched"


def annotate_searches(
    listings: pd.DataFrame,
    searches: pd.DataFrame,
    *,
    query_col: str = "query",
    city_col: str = "city",
    title_col: str = "title",
    category_col: str = "category",
    min_score: float = 1.0,
) -> pd.DataFrame:
    """Add ``n_results`` and (if missing) ``category`` to each search.

    Category of a search is inferred from its best-matching listing across all
    cities, so zero-result searches in one city still get a category.
    """
    rows = listings.to_dict("records")
    idx = ListingIndex(rows, text_key=title_col)
    out = searches.copy()
    n_results, inferred = [], []
    for _, s in out.iterrows():
        city = s.get(city_col) if city_col in out.columns else None
        local = idx.search(str(s[query_col]), city=city, top_k=50, min_score=min_score)
        n_results.append(len(local))
        best = idx.search(str(s[query_col]), top_k=1, min_score=min_score)
        inferred.append(best[0].listing.get(category_col) if best else UNMATCHED)
    out["n_results"] = n_results
    if category_col not in out.columns:
        out[category_col] = inferred
    else:
        out[category_col] = out[category_col].fillna(pd.Series(inferred, index=out.index))
    return out


def supply_demand_report(
    listings: pd.DataFrame,
    searches: pd.DataFrame,
    *,
    by: Sequence[str] = ("category", "city"),
    dedupe_listings: bool = True,
    under_ratio: float = 3.0,
    over_ratio: float = 0.5,
    zero_result_threshold: float = 0.3,
) -> pd.DataFrame:
    """Build the per-segment supply–demand table.

    ``listings`` needs ``title`` plus the ``by`` columns; optional ``price``,
    ``created_at`` and ``sold_at`` (datetimes). ``searches`` needs ``query``
    and ``city``; ``category`` and ``n_results`` are inferred if absent.
    """
    by = list(by)
    supply = listings.reset_index(drop=True)
    if dedupe_listings and len(supply):
        clusters = find_duplicates(supply.to_dict("records"), block_keys=tuple(by))
        drop = [i for c in clusters for i in c[1:]]
        supply = supply.drop(index=drop).reset_index(drop=True)

    demand = searches
    if "n_results" not in demand.columns or any(c not in demand.columns for c in by):
        demand = annotate_searches(supply, demand)

    s = supply.groupby(by, dropna=False).agg(active_listings=("title", "size"))
    if "sold_at" in supply.columns:
        sold = supply["sold_at"].notna()
        s["sold"] = sold.groupby([supply[c] for c in by], dropna=False).sum()
        s["sell_through_rate"] = s["sold"] / s["active_listings"]
        if "created_at" in supply.columns:
            days = (supply["sold_at"] - supply["created_at"]).dt.total_seconds() / 86400
            s["median_days_to_sell"] = days.groupby([supply[c] for c in by], dropna=False).median()

    d = demand.groupby(by, dropna=False).agg(
        searches=("query", "size"),
        zero_result_searches=("n_results", lambda x: int((x == 0).sum())),
    )
    report = s.join(d, how="outer").fillna(
        {"active_listings": 0, "searches": 0, "zero_result_searches": 0}
    )
    report["zero_result_rate"] = np.where(
        report["searches"] > 0,
        report["zero_result_searches"] / report["searches"].clip(lower=1),
        0.0,
    )
    report["search_to_listing_ratio"] = report["searches"] / report["active_listings"].clip(lower=1)
    total_unmet = report["zero_result_searches"].sum()
    report["unmet_demand_share"] = (
        report["zero_result_searches"] / total_unmet if total_unmet else 0.0
    )

    def _status(r: pd.Series) -> str:
        if r["search_to_listing_ratio"] >= under_ratio or (
            r["zero_result_rate"] >= zero_result_threshold and r["searches"] > 0
        ):
            return "undersupplied"
        if r["search_to_listing_ratio"] <= over_ratio and r["active_listings"] > 0:
            return "oversupplied"
        return "balanced"

    report["status"] = report.apply(_status, axis=1)
    int_cols = ["active_listings", "searches", "zero_result_searches"] + (
        ["sold"] if "sold" in report.columns else []
    )
    report[int_cols] = report[int_cols].fillna(0).astype(int)
    return report.sort_values("unmet_demand_share", ascending=False).round(3)
