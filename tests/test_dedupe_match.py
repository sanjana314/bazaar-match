from bazaar_match import ListingIndex, dedupe, find_duplicates

LISTINGS = [
    {
        "title": "iPhone 13 128GB mint condition with box",
        "category": "phones",
        "city": "Pune",
        "price": 38000,
        "seller_id": "s1",
    },
    {
        "title": "iphone 13 128gb mint condition with box - urgent",
        "category": "phones",
        "city": "Pune",
        "price": 37000,
        "seller_id": "s1",
    },
    {
        "title": "iPhone 13 256GB mint condition with box",
        "category": "phones",
        "city": "Pune",
        "price": 42000,
        "seller_id": "s1",
    },  # different storage
    {
        "title": "Samsung Galaxy S21 128GB used",
        "category": "phones",
        "city": "Delhi",
        "price": 24000,
        "seller_id": "s2",
    },
    {
        "title": "Honda Activa 6G 1 saal purana",
        "category": "bikes",
        "city": "Pune",
        "price": 55000,
        "seller_id": "s3",
    },
]


def test_find_duplicates_catches_repost_only():
    assert find_duplicates(LISTINGS) == [[0, 1]]


def test_cross_seller_copies_ignored_by_default():
    rows = [dict(LISTINGS[0]), dict(LISTINGS[1], seller_id="s9")]
    assert find_duplicates(rows) == []
    assert find_duplicates(rows, seller_key=None) == [[0, 1]]


def test_dedupe_keeps_first():
    out = dedupe(LISTINGS)
    assert len(out) == 4 and out[0] is LISTINGS[0]


def test_search_ranks_and_filters():
    idx = ListingIndex(LISTINGS)
    res = idx.search("iphone 13 128gb")
    assert res[0].listing["title"].lower().startswith("iphone 13 128")
    assert all(m.listing["category"] == "phones" for m in res)
    assert idx.search("iphone 13", city="Delhi") == []
    under = idx.search("iphone 13 under 40k")
    assert all(m.listing["price"] <= 40_000 for m in under) and under


def test_search_hinglish_query():
    idx = ListingIndex(LISTINGS)
    res = idx.search("activa purana")
    assert res and res[0].listing["category"] == "bikes"


def test_model_number_mismatch_penalised():
    rows = [
        {"title": "iPhone 12 128GB mint", "city": "Pune", "price": 28000},
        {"title": "iPhone 13 128GB used", "city": "Pune", "price": 36000},
    ]
    res = ListingIndex(rows).search("iphone 13 128gb")
    assert res[0].listing["title"].startswith("iPhone 13")
