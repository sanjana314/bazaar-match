# bazaar-match

**Listing matching, de-duplication, price bands and supply–demand analytics for Indian C2C marketplaces.**

[![CI](https://github.com/sanjana314/bazaar-match/actions/workflows/ci.yml/badge.svg)](https://github.com/sanjana314/bazaar-match/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

Second-hand marketplaces in India (think OLX, Quikr, Facebook Marketplace, Cashify-style resale) all solve the same problems again and again:

- Titles are messy and written in mixed languages: *"iphone 13 128gb bilkul naya, 1 saal purana, dabba bill ke saath ₹38k"*
- Sellers repost the same item to bump it, so supply counts are inflated
- Prices contain typos and placeholders (₹1, ₹99,999, an extra zero)
- Growth teams need to know **where buyers search and find nothing**, which tells them which sellers to go and get

`bazaar-match` is a small, dependency-light toolkit for exactly these problems.

| Module | What it does |
|---|---|
| `normalize` | Hinglish→English tokens; extracts brand, storage, RAM, condition and price (`15k`, `1.2 lakh`, `₹15,999`) |
| `dedupe` | Blocked shingle-Jaccard near-duplicate detection with attribute vetoes (128GB ≠ 256GB) |
| `match` | BM25 search with brand/storage boosts and city and budget filters ("under 20k") |
| `pricing` | Outlier-robust price bands per segment, plus a price suggestion that falls back to broader segments |
| `supply_demand` | Per category × city: zero-result rate, search-to-listing ratio, sell-through, unmet-demand share, status |
| `synth` | Deterministic synthetic listings and searches, so you can build and benchmark without private data |

## Install

```bash
pip install bazaar-match            # once published to PyPI
# or from source
pip install -e ".[dev]"
```

## Quick start

```python
from bazaar_match import (
    normalize_listing,
    ListingIndex,
    dedupe,
    generate_listings,
    generate_searches,
    supply_demand_report,
    price_bands,
)

normalize_listing("Redmi Note 12 Pro 8GB RAM 128GB ekdum mint ₹14,500")
# brand='xiaomi', storage_gb=128, ram_gb=8, condition='like-new', price_inr=14500.0

listings = generate_listings(1500)  # or your own DataFrame
searches = generate_searches(4000)

idx = ListingIndex(listings.to_dict("records"))
idx.search("iphone 13 under 40k", city="Pune")[:3]

report = supply_demand_report(listings, searches, by=("category", "city"))
report[report.status == "undersupplied"].head()
```

### CLI

```bash
bazaar-match demo                                   # full pipeline on synthetic data
bazaar-match normalize "Activa 6G 2 saal purana 45k"
bazaar-match report listings.csv searches.csv --by category,city -o report.csv
```

Sample `demo` output:

```
            active_listings  searches  zero_result_rate  search_to_listing_ratio  unmet_demand_share         status
_unmatched                0       249             1.000                  249.000               0.454  undersupplied
phones                  316      1363             0.070                    4.313               0.173  undersupplied
laptops                 279       947             0.078                    3.394               0.135  undersupplied
furniture               305       349             0.120                    1.144               0.077       balanced
```

`_unmatched` holds searches that matched no listing in any category. That's pure unmet demand, and often the best signal for which category to launch next.

## Data format

**Listings:** `title`, `category`, `city`. Optional: `price`, `seller_id`, `condition`, `created_at`, `sold_at`.
**Searches:** `query`, `city`. Optional: `category`, `n_results` (inferred if missing).

## Metric definitions

| Metric | Definition |
|---|---|
| `zero_result_rate` | searches with 0 matching listings in the same city ÷ searches |
| `search_to_listing_ratio` | searches ÷ active (de-duplicated) listings |
| `sell_through_rate` | listings with `sold_at` ÷ listings |
| `unmet_demand_share` | segment's zero-result searches ÷ all zero-result searches |
| `status` | `undersupplied` if ratio ≥ 3 or zero-result rate ≥ 30%; `oversupplied` if ratio ≤ 0.5 (both thresholds configurable) |

## Roadmap

See [ROADMAP.md](ROADMAP.md). Highlights: Devanagari and other Indic scripts, embedding-based matching, a category taxonomy, and a benchmark dataset.

## Contributing

PRs welcome, especially brand aliases, Hinglish vocabulary and regional-language support. See [CONTRIBUTING.md](CONTRIBUTING.md) and issues labelled `good first issue`.

## License

MIT
