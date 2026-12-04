import pandas as pd
LAGS=(1,7,14,28)
WINDOWS=(7,28)
FEATURES=[f"lag_{n}" for n in LAGS]+[f"mean_{n}" for n in WINDOWS]+["weekday","month","day"]

def validate(frame):
    df=frame[["series_id","date","units"]].copy()
    df["date"]=pd.to_datetime(df.date,errors="raise").dt.normalize()
    df["units"]=pd.to_numeric(df.units,errors="raise")
    if df.isna().any().any() or (df.units<0).any() or df.duplicated(["series_id","date"]).any():
        raise ValueError("Invalid or duplicate daily demand")
    df=df.sort_values(["series_id","date"])
    gaps=df.groupby("series_id").date.diff().dropna()
    if (gaps!=pd.Timedelta(days=1)).any():
        raise ValueError("Daily series must be contiguous; missing observations are not automatically zero")
    return df

def make_features(frame):
    df=validate(frame)
    grouped=df.groupby("series_id",sort=False).units
    for n in LAGS:
        df[f"lag_{n}"]=grouped.shift(n)
    for n in WINDOWS:
        df[f"mean_{n}"]=grouped.transform(lambda s:s.shift(1).rolling(n).mean())
    df["weekday"]=df.date.dt.dayofweek
    df["month"]=df.date.dt.month
    df["day"]=df.date.dt.day
    return df.dropna(subset=FEATURES)
