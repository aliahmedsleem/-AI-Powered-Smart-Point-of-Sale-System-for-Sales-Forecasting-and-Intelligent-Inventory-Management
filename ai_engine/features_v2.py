"""Causal features for daily demand; future price/calendar inputs must be known at forecast origin."""
import numpy as np
import pandas as pd

LAGS=(1,7,14,28,56)
WINDOWS=(7,28,56)
FEATURES=["weekday","month","week","weekend","sell_price","price_missing","price_ratio","snap","event_count"] + [f"lag_{n}" for n in LAGS] + [f"{kind}_{n}" for n in WINDOWS for kind in ("mean","std","zero_rate")]

def make_features(frame):
    d=frame.copy()
    d["date"]=pd.to_datetime(d.date)
    d=d.sort_values(["series_id","date"]).reset_index(drop=True)
    if d.duplicated(["series_id","date"]).any():
        raise ValueError("Duplicate series/date")
    gaps=d.groupby("series_id").date.diff().dropna()
    if gaps.dt.total_seconds().ne(86400).any():
        raise ValueError("Non-contiguous history")
    if not np.isfinite(d.units).all() or (d.units<0).any():
        raise ValueError("Invalid demand")
    g=d.groupby("series_id",sort=False)
    d["weekday"]=d.date.dt.dayofweek
    d["month"]=d.date.dt.month
    d["week"]=d.date.dt.isocalendar().week.astype(int)
    d["weekend"]=d.weekday.ge(5).astype(int)
    d["event_count"]=sum(d[c].fillna("None").ne("None").astype(int) for c in ("event_name_1","event_name_2"))
    prior_price=g.sell_price.shift(7)
    d["price_ratio"]=(d.sell_price/prior_price.where(prior_price>0)).replace([np.inf,-np.inf],np.nan).fillna(1)
    for n in LAGS:
        d[f"lag_{n}"]=g.units.shift(n)
    for n in WINDOWS:
        d[f"mean_{n}"]=g.units.transform(lambda x:x.shift(1).rolling(n).mean())
        d[f"std_{n}"]=g.units.transform(lambda x:x.shift(1).rolling(n).std(ddof=0))
        d[f"zero_rate_{n}"]=g.units.transform(lambda x:x.eq(0).astype(float).shift(1).rolling(n).mean())
    return d.dropna(subset=FEATURES)
