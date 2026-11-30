"""End-to-end example on synthetic data. Run: python examples/quickstart.py"""

from bazaar_match import (
    ListingIndex,
    find_duplicates,
    generate_listings,
    generate_searches,
    price_bands,
    suggest_price,
    supply_demand_report,
)

listings = generate_listings(1500, seed=42)
searches = generate_searches(4000, seed=43)

dups = find_duplicates(listings.to_dict("records"), block_keys=("category", "city"))
print(f"Found {len(dups)} duplicate clusters among {len(listings)} listings")

idx = ListingIndex(listings.to_dict("records"))
for m in idx.search("iphone 13 128gb under 40k", city="Mumbai", top_k=3):
    print(f"  {m.score:5.2f}  ₹{m.listing['price']:>7,}  {m.listing['title']}")

bands = price_bands(listings, by=("category", "condition"))
print(
    "Suggested price for a used laptop:",
    suggest_price({"category": "laptops", "condition": "used"}, bands),
)

report = supply_demand_report(listings, searches, by=("category", "city"))
print("\nTop 10 undersupplied segments (recruit sellers here):")
print(
    report[report.status == "undersupplied"].head(10)[
        ["searches", "active_listings", "zero_result_rate", "search_to_listing_ratio"]
    ]
)
