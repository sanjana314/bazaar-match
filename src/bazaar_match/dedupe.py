"""Near-duplicate listing detection.

Sellers often re-post the same item (slightly reworded) to bump it, or list it
in several cities. Duplicates inflate "supply" and hurt buyer trust, so they
should be collapsed before computing supply–demand metrics.

Approach: block candidates by (category, brand) to avoid O(n^2) comparisons,
compare character-shingle Jaccard similarity, veto pairs whose hard
attributes conflict (e.g. 128GB vs 256GB), then union-find into clusters.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from .normalize import normalize_listing


def shingles(text: str, k: int = 3) -> set[str]:
    text = f" {text} "
    if len(text) <= k:
        return {text}
    return {text[i : i + k] for i in range(len(text) - k + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _conflict(a: Any, b: Any) -> bool:
    return a is not None and b is not None and a != b


def _price_conflict(a: float | None, b: float | None, tolerance: float) -> bool:
    if a is None or b is None or max(a, b) == 0:
        return False
    return abs(a - b) / max(a, b) > tolerance


def find_duplicates(
    listings: Iterable[Mapping[str, Any]],
    *,
    text_key: str = "title",
    block_keys: tuple[str, ...] = ("category",),
    threshold: float = 0.6,
    price_tolerance: float = 0.25,
    seller_key: str | None = "seller_id",
) -> list[list[int]]:
    """Return clusters (lists of row indices) of near-duplicate listings.

    Only clusters with 2+ members are returned.

    Args:
        listings: rows with at least ``text_key``; optional ``price``.
        block_keys: fields that must be equal for two rows to be compared.
            The extracted brand is always added to the block.
        threshold: minimum shingle Jaccard similarity.
        price_tolerance: max relative price difference allowed.
        seller_key: if set and both rows have a seller, only same-seller
            reposts are considered duplicates. Set ``None`` to also catch
            cross-seller copies (e.g. scam listings reusing text).
    """
    rows = list(listings)
    norm = [normalize_listing(str(r.get(text_key, ""))) for r in rows]
    sh = [shingles(n.text) for n in norm]

    blocks: dict[tuple, list[int]] = defaultdict(list)
    for i, (r, n) in enumerate(zip(rows, norm, strict=True)):
        key = tuple(r.get(k) for k in block_keys) + (n.brand,)
        blocks[key].append(i)

    uf = _UnionFind(len(rows))
    for idxs in blocks.values():
        for x in range(len(idxs)):
            i = idxs[x]
            for y in range(x + 1, len(idxs)):
                j = idxs[y]
                a, b = norm[i], norm[j]
                if _conflict(a.storage_gb, b.storage_gb) or _conflict(a.ram_gb, b.ram_gb):
                    continue
                if _conflict(a.condition, b.condition):
                    continue
                pa = rows[i].get("price", a.price_inr)
                pb = rows[j].get("price", b.price_inr)
                if _price_conflict(pa, pb, price_tolerance):
                    continue
                if seller_key and _conflict(rows[i].get(seller_key), rows[j].get(seller_key)):
                    continue
                if jaccard(sh[i], sh[j]) >= threshold:
                    uf.union(i, j)

    clusters: dict[int, list[int]] = defaultdict(list)
    for i in range(len(rows)):
        clusters[uf.find(i)].append(i)
    return sorted((c for c in clusters.values() if len(c) > 1), key=lambda c: c[0])


def dedupe(listings: Iterable[Mapping[str, Any]], **kwargs: Any) -> list[Mapping[str, Any]]:
    """Return listings with duplicates removed (keeps the first of each cluster)."""
    rows = list(listings)
    drop = {i for c in find_duplicates(rows, **kwargs) for i in c[1:]}
    return [r for i, r in enumerate(rows) if i not in drop]
