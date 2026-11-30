"""Command line interface: ``bazaar-match demo|report|normalize``."""

from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from .normalize import normalize_listing
from .pricing import price_bands
from .supply_demand import supply_demand_report
from .synth import generate_listings, generate_searches


def _read(path: str) -> pd.DataFrame:
    if path.endswith(".parquet"):
        return pd.read_parquet(path)
    cols = pd.read_csv(path, nrows=0).columns
    dates = [c for c in ("created_at", "sold_at", "ts") if c in cols]
    return pd.read_csv(path, parse_dates=dates, date_format="ISO8601")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bazaar-match", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("demo", help="run the full pipeline on synthetic data")
    d.add_argument("--listings", type=int, default=1500)
    d.add_argument("--searches", type=int, default=4000)
    d.add_argument("--seed", type=int, default=42)

    r = sub.add_parser("report", help="supply–demand report from CSV files")
    r.add_argument("listings_csv")
    r.add_argument("searches_csv")
    r.add_argument("--by", default="category,city")
    r.add_argument("-o", "--output", help="write CSV here instead of stdout")

    n = sub.add_parser("normalize", help="normalise a single listing title")
    n.add_argument("text")

    args = p.parse_args(argv)

    if args.cmd == "normalize":
        res = normalize_listing(args.text)
        print(
            json.dumps(
                {k: v for k, v in res.__dict__.items() if k != "extra"},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.cmd == "demo":
        listings = generate_listings(args.listings, seed=args.seed)
        searches = generate_searches(args.searches, seed=args.seed + 1)
        report = supply_demand_report(listings, searches, by=("category",))
        pd.set_option("display.width", 160)
        print("== Supply–demand by category ==")
        print(report.to_string())
        print("\n== Price bands (phones) ==")
        bands = price_bands(listings[listings.category == "phones"], by=("category", "condition"))
        print(bands.to_string())
        return 0

    if args.cmd == "report":
        report = supply_demand_report(
            _read(args.listings_csv), _read(args.searches_csv), by=tuple(args.by.split(","))
        )
        if args.output:
            report.to_csv(args.output)
        else:
            report.to_csv(sys.stdout)
        return 0
    return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
