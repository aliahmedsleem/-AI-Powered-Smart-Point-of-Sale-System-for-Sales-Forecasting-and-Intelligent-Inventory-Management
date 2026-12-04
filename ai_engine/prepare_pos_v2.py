import argparse
from pathlib import Path
import numpy as np
import pandas as pd

def prepare(source,output,calendar_output,horizon=30):
    d=pd.read_csv(source,parse_dates=["date"])
    if d.empty or not d.series_id.astype(str).str.fullmatch(r"pos:[1-9][0-9]*").all():
        raise ValueError("Expected actual POS product identifiers")
    if d.duplicated(["series_id","date"]).any() or not np.isfinite(d.units).all() or (d.units<0).any():
        raise ValueError("Invalid POS history")
    d=d.sort_values(["series_id","date"])
    if d.groupby("series_id").date.diff().dropna().dt.total_seconds().ne(86400).any():
        raise ValueError("Missing daily observations")
    end=d.date.max()
    counts=d.groupby("series_id").date.agg(["size","max"])
    eligible=counts.index[(counts["size"]>=112+2*horizon)&(counts["max"]==end)]
    d=d[d.series_id.isin(eligible)].copy()
    if d.empty: raise ValueError("No products with sufficient complete history")
    # Unknown price and unavailable event/SNAP covariates are neutral placeholders,
    # not observed prices or evidence that holidays did not occur.
    d["sell_price"]=0.
    d["price_missing"]=1
    d["state_id"]="POS"
    d["snap"]=0
    for c in ("event_name_1","event_name_2"): d[c]="None"
    cal=pd.DataFrame({"date":pd.date_range(d.date.min(),end+pd.Timedelta(days=30))})
    for c in ("event_name_1","event_name_2"): cal[c]="None"
    for s in ("CA","TX","WI"): cal["snap_"+s]=0
    for path,frame in ((output,d),(calendar_output,cal)):
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        frame.to_csv(path,index=False)
    print(f"Eligible products: {len(eligible)}; excluded: {len(counts)-len(eligible)}")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True)
    p.add_argument("--output",default="data/pos_v2.csv")
    p.add_argument("--calendar-output",default="data/pos_calendar.csv")
    p.add_argument("--horizon",type=int,choices=[7,14,30],default=30)
    a=p.parse_args();prepare(a.source,a.output,a.calendar_output,a.horizon)
