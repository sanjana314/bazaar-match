import pandas as pd

from bazaar_match import (
    flag_price_outliers,
    generate_listings,
    generate_searches,
    price_bands,
    suggest_price,
    supply_demand_report,
)
from bazaar_match.cli import main


def test_synth_is_deterministic():
    a = generate_listings(50, seed=1)
    b = generate_listings(50, seed=1)
    pd.testing.assert_frame_equal(a, b)
    assert {"title", "category", "city", "price", "created_at", "sold_at"} <= set(a.columns)


def test_price_outliers_flagged():
    df = pd.DataFrame(
        {
            "category": ["phones"] * 8,
            "price": [10000, 10500, 9800, 10200, 9900, 10100, 150000, 1],
        }
    )
    flags = flag_price_outliers(df, by=("category",))
    assert flags.tolist()[-2:] == [True, True]
    assert not flags.iloc[:6].any()


def test_price_bands_and_suggest():
    listings = generate_listings(800, seed=3)
    bands = price_bands(listings, by=("category", "condition"))
    assert (bands["p25"] <= bands["median"]).all()
    assert (bands["median"] <= bands["p75"]).all()
    s = suggest_price({"category": "phones", "condition": "used"}, bands)
    assert s and s["low"] <= s["fair"] <= s["high"]
    # Unknown condition backs off to category level
    s2 = suggest_price({"category": "phones", "condition": "refurbished"}, bands)
    assert s2 and s2["segment_depth"] == 1


def test_supply_demand_report_finds_imbalance():
    listings = generate_listings(600, seed=5)
    searches = generate_searches(1500, seed=6)
    rep = supply_demand_report(listings, searches, by=("category",))
    assert set(listings["category"].unique()) <= set(rep.index)
    # Searches with no supply anywhere are reported, not dropped
    assert set(rep.index) - set(listings["category"].unique()) <= {"_unmatched"}
    assert {"undersupplied", "oversupplied", "balanced"} >= set(rep["status"])
    # Synthetic demand is skewed towards phones and away from furniture
    assert (
        rep.loc["phones", "search_to_listing_ratio"]
        > rep.loc["furniture", "search_to_listing_ratio"]
    )
    assert abs(rep["unmet_demand_share"].sum() - 1) < 0.01


def test_cli_normalize(capsys):
    assert main(["normalize", "iPhone 12 64GB naya ₹30k"]) == 0
    out = capsys.readouterr().out
    assert '"brand": "apple"' in out and '"price_inr": 30000.0' in out


def test_cli_report_roundtrip(tmp_path):
    generate_listings(200, seed=1).to_csv(tmp_path / "l.csv", index=False)
    generate_searches(300, seed=2).to_csv(tmp_path / "s.csv", index=False)
    out = tmp_path / "r.csv"
    assert (
        main(
            [
                "report",
                str(tmp_path / "l.csv"),
                str(tmp_path / "s.csv"),
                "--by",
                "category",
                "-o",
                str(out),
            ]
        )
        == 0
    )
    assert "search_to_listing_ratio" in out.read_text()
