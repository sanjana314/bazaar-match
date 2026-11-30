import pytest

from bazaar_match import normalize_listing, parse_price, tokenize


@pytest.mark.parametrize(
    "text,expected",
    [
        ("₹15k", 15_000),
        ("Rs. 1.2 lakh", 120_000),
        ("price 45k fix", 45_000),
        ("INR 15,999", 15_999),
        ("no price here", None),
    ],
)
def test_parse_price(text, expected):
    assert parse_price(text) == expected


def test_hinglish_tokens_translated():
    toks = tokenize("iPhone bilkul naya, 1 saal purana")
    assert "new" in toks and "used" in toks and "year" in toks
    assert "bilkul" not in toks


def test_normalize_extracts_attributes():
    n = normalize_listing("Redmi Note 12 Pro 5G 8GB RAM 128GB ekdum mint ₹14,500")
    assert n.brand == "xiaomi"
    assert n.storage_gb == 128
    assert n.ram_gb == 8
    assert n.condition == "like-new"
    assert n.price_inr == 14_500
    assert "14" not in n.tokens  # price removed from tokens


def test_worst_condition_wins():
    assert normalize_listing("used phone, screen tuta hai").condition == "for-parts"


def test_tb_storage():
    assert normalize_listing("MacBook 1TB").storage_gb == 1024
