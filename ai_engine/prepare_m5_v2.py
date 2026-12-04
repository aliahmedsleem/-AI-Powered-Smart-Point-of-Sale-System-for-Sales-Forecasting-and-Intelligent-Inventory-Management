"""Prepare enriched M5 history without changing the V1 dataset."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

def prepare(sales_path, calendar_path, prices_path, output, limit=1000):
    sales = pd.read_csv(sales_path)
    if limit < 0:
        raise ValueError("Limit must be nonnegative")
    if limit and limit < len(sales):
        # Round-robin across shuffled store/category groups.
        sales = sales.sample(frac=1, random_state=42)
        sales["_rank"] = sales.groupby(["store_id", "cat_id"]).cumcount()
        sales = sales.sort_values("_rank", kind="stable").head(limit)
    days = [c for c in sales if c.startswith("d_") and c[2:].isdigit()]
    calendar = pd.read_csv(calendar_path)
    cols = ["d", "date", "wm_yr_wk", "event_name_1", "event_type_1",
            "event_name_2", "event_type_2", "snap_CA", "snap_TX", "snap_WI"]
    long = sales.melt(id_vars=["id","item_id","store_id","cat_id","state_id"],
                      value_vars=days, var_name="d", value_name="units")
    long = long.merge(calendar[cols], on="d", how="left", validate="many_to_one")
    if long.date.isna().any() or long.units.isna().any() or (long.units < 0).any():
        raise ValueError("Invalid calendar or demand")
    prices = pd.read_csv(prices_path, usecols=["store_id","item_id","wm_yr_wk","sell_price"])
    keys = ["store_id","item_id"]
    prices = prices.merge(sales[keys].drop_duplicates(), on=keys, how="inner")
    long = long.merge(prices, on=keys+["wm_yr_wk"], how="left", validate="many_to_one")
    long = long.rename(columns={"id":"series_id","cat_id":"category"})
    long = long.sort_values(["series_id","date"])
    long["price_missing"] = long.sell_price.isna().astype("int8")
    # No backward filling: future prices must not leak into history.
    long["sell_price"] = long.groupby("series_id").sell_price.ffill()
    long["sell_price"] = long.sell_price.fillna(0)
    long["snap"] = np.select([long.state_id.eq(s) for s in ("CA","TX","WI")],
                             [long.snap_CA,long.snap_TX,long.snap_WI], default=0)
    for col in ["event_name_1","event_type_1","event_name_2","event_type_2"]:
        long[col] = long[col].fillna("None")
    long = long.drop(columns=["d","snap_CA","snap_TX","snap_WI"])
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    long.to_csv(output,index=False)
    print(f"Prepared {len(long):,} rows across {long.series_id.nunique()} series")
    print("Original missing prices:", int(long.price_missing.sum()))
    print(long[["series_id","store_id","category"]].drop_duplicates().groupby(["store_id","category"]).size())

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sales", required=True)
    p.add_argument("--calendar", required=True)
    p.add_argument("--prices", required=True)
    p.add_argument("--output", default="data/daily_sales_v2.csv")
    p.add_argument("--limit", type=int, default=1000)
    a = p.parse_args()
    prepare(a.sales,a.calendar,a.prices,a.output,a.limit)
