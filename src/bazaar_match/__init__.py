"""bazaar-match: listing matching & supply–demand analytics for Indian C2C marketplaces."""

from .dedupe import dedupe, find_duplicates
from .match import ListingIndex, Match
from .normalize import NormalizedListing, normalize_listing, parse_price, register_brand, tokenize
from .pricing import flag_price_outliers, price_bands, suggest_price
from .supply_demand import annotate_searches, supply_demand_report
from .synth import generate_listings, generate_searches

__version__ = "0.1.0"

__all__ = [
    "ListingIndex",
    "Match",
    "NormalizedListing",
    "annotate_searches",
    "dedupe",
    "find_duplicates",
    "flag_price_outliers",
    "generate_listings",
    "generate_searches",
    "normalize_listing",
    "parse_price",
    "price_bands",
    "register_brand",
    "suggest_price",
    "supply_demand_report",
    "tokenize",
]
