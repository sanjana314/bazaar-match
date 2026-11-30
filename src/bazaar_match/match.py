"""Match buyer searches (demand) to listings (supply).

A small, dependency-free BM25 index with marketplace-aware re-ranking:
brand / storage agreement boosts, budget and city filters. Good enough as a
baseline and as the "did this search find supply?" signal used by
:mod:`bazaar_match.supply_demand`.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .normalize import normalize_listing

_UNIT_SUFFIXES = ("gb", "tb", "k", "kg", "l", "inch", "ton", "mp")
_NON_MODEL = {"3g", "4g", "5g"}


def _is_model_token(tok: str) -> bool:
    """Tokens like '13', 's21', '6g' identify a model; '128gb' or '7kg' do not."""
    if tok in _NON_MODEL:
        return False
    return any(c.isdigit() for c in tok) and not tok.endswith(_UNIT_SUFFIXES)


@dataclass(frozen=True)
class Match:
    index: int
    score: float
    listing: Mapping[str, Any]


class ListingIndex:
    """BM25 index over listing titles.

    Example:
        >>> idx = ListingIndex([{"title": "iPhone 13 128GB", "city": "Pune", "price": 38000}])
        >>> idx.search("iphone 13", city="Pune")[0].score > 0
        True
    """

    def __init__(
        self,
        listings: Iterable[Mapping[str, Any]],
        *,
        text_key: str = "title",
        k1: float = 1.2,
        b: float = 0.75,
    ) -> None:
        self.listings = list(listings)
        self.k1, self.b = k1, b
        self._norm = [normalize_listing(str(r.get(text_key, ""))) for r in self.listings]
        self._tf = [Counter(n.tokens) for n in self._norm]
        self._len = [len(n.tokens) for n in self._norm]
        self._avg_len = (sum(self._len) / len(self._len)) if self._len else 0.0
        self._postings: dict[str, list[int]] = defaultdict(list)
        for i, tf in enumerate(self._tf):
            for tok in tf:
                self._postings[tok].append(i)
        n = len(self.listings)
        self._idf = {
            t: math.log(1 + (n - len(p) + 0.5) / (len(p) + 0.5)) for t, p in self._postings.items()
        }

    def __len__(self) -> int:
        return len(self.listings)

    def _bm25(self, i: int, q_tokens: list[str]) -> float:
        score = 0.0
        tf, dl = self._tf[i], self._len[i]
        for t in q_tokens:
            f = tf.get(t, 0)
            if not f:
                continue
            denom = f + self.k1 * (1 - self.b + self.b * dl / (self._avg_len or 1))
            score += self._idf[t] * f * (self.k1 + 1) / denom
        return score

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        city: str | None = None,
        max_price: float | None = None,
        min_score: float = 0.0,
    ) -> list[Match]:
        """Return the best matching listings for a buyer query.

        Budget can be given via ``max_price`` or inside the query ("under 20k").
        """
        q = normalize_listing(query)
        budget = max_price if max_price is not None else q.price_inr
        q_models = [t for t in q.tokens if _is_model_token(t)]
        candidates: set[int] = set()
        for t in q.tokens:
            candidates.update(self._postings.get(t, ()))

        results: list[Match] = []
        for i in candidates:
            row, n = self.listings[i], self._norm[i]
            if city and str(row.get("city", "")).lower() != city.lower():
                continue
            price = row.get("price", n.price_inr)
            if budget is not None and price is not None and price > budget:
                continue
            s = self._bm25(i, q.tokens)
            if q.brand and n.brand:
                s *= 1.25 if q.brand == n.brand else 0.5
            if q.storage_gb and n.storage_gb:
                s *= 1.15 if q.storage_gb == n.storage_gb else 0.8
            # Model numbers matter: "iphone 13" should not rank an iPhone 12 first.
            missing = sum(1 for t in q_models if t not in self._tf[i])
            s *= 0.4**missing
            if s > min_score:
                results.append(Match(i, s, row))
        results.sort(key=lambda m: (-m.score, m.index))
        return results[:top_k]
