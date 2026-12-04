"""Calibrate a fixed model family on rolling historical origins before validation/test."""
import argparse
from pathlib import Path
import pandas as pd
from train_v2 import load_history,forecast,fit
from models_v2 import build_xgboost,MultivariateLSTM

def residuals(history, predictions, lead):
    if lead<1: raise ValueError("Invalid lead")
    p=predictions.merge(history[["series_id","date","units"]],on=["series_id","date"],
        suffixes=("_pred","_actual"),validate="one_to_one")
    if len(p)!=len(predictions): raise ValueError("Missing actual demand")
    p["error"]=p.units_actual-p.units_pred
    g=p.groupby("series_id")
    if not g.size().eq(lead).all(): raise ValueError("Incomplete lead window")
    return g.error.sum().rename("error").reset_index()

def run(data,calendar_path,output,name,lead=7,windows=20,device="cpu",epochs=15,holdout=30):
    if not 1<=lead<=30 or windows<20 or holdout not in (7,14,30):
        raise ValueError("Invalid calibration configuration")
    d=load_history(data)
    cal=pd.read_csv(calendar_path,parse_dates=["date"])
    # Reserve both validation and test horizons.
    cutoff=d.date.max()-pd.Timedelta(days=2*holdout)
    first=cutoff-pd.Timedelta(days=lead*windows-1)
    factories={"seasonal_naive":lambda:None,"croston_sba":lambda:None,"tsb":lambda:None,
               "xgboost":lambda:build_xgboost(device),
               "lstm_v2":lambda:MultivariateLSTM(epochs=epochs,device=device)}
    rows=[]
    for i in range(windows):
        start=first+pd.Timedelta(days=i*lead)
        h=d[d.date<start]
        if h.series_id.nunique()!=d.series_id.nunique() or h.groupby("series_id").size().min()<112:
            raise ValueError("Insufficient calibration history")
        model=factories[name]()
        fit(name,model,h)
        p=forecast(name,model,h,cal,lead)
        r=residuals(d,p,lead)
        r["origin"]=start-pd.Timedelta(days=1)
        r["lead_days"]=lead
        r["model"]=name
        rows.append(r)
        print(f"Calibration {i+1}/{windows}",flush=True)
    out=Path(output);out.parent.mkdir(parents=True,exist_ok=True)
    pd.concat(rows,ignore_index=True).to_csv(out,index=False)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True);p.add_argument("--calendar",required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--model",required=True,choices=["seasonal_naive","croston_sba","tsb","xgboost","lstm_v2"])
    p.add_argument("--lead",type=int,default=7);p.add_argument("--windows",type=int,default=20)
    p.add_argument("--device",choices=["cpu","cuda"],default="cpu")
    p.add_argument("--epochs",type=int,default=15);p.add_argument("--holdout",type=int,default=30)
    a=p.parse_args();run(a.data,a.calendar,a.output,a.model,a.lead,a.windows,a.device,a.epochs,a.holdout)
