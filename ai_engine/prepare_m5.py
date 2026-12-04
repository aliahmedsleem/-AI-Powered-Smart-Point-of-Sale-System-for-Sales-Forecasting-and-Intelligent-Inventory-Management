"""Convert official M5 training sales and calendar into daily demand CSV."""
import argparse
from pathlib import Path
import pandas as pd

def prepare(sales_path,calendar_path,output,limit=100,store=None):
    sales=pd.read_csv(sales_path)
    if store:
        sales=sales[sales.store_id==store]
    if limit:
        sales=sales.head(limit)
    if sales.empty:
        raise ValueError("No matching series")
    days=[c for c in sales.columns if c.startswith("d_") and c[2:].isdigit()]
    calendar=pd.read_csv(calendar_path,usecols=["d","date"])
    long=sales.melt(id_vars=["id","item_id","store_id","cat_id"],value_vars=days,var_name="d",value_name="units")
    long=long.merge(calendar,on="d",how="left",validate="many_to_one")
    if long.date.isna().any() or (long.units<0).any():
        raise ValueError("Invalid calendar or demand")
    long=long.rename(columns={"id":"series_id","cat_id":"category"})
    long=long[["series_id","item_id","store_id","category","date","units"]].sort_values(["series_id","date"])
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    long.to_csv(output,index=False)
    print(f"Prepared {len(long):,} rows across {long.series_id.nunique()} series")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--sales",required=True)
    p.add_argument("--calendar",required=True)
    p.add_argument("--output",default="data/daily_sales.csv")
    p.add_argument("--limit",type=int,default=100,help="0 means all series")
    p.add_argument("--store")
    a=p.parse_args()
    prepare(a.sales,a.calendar,a.output,a.limit,a.store)
