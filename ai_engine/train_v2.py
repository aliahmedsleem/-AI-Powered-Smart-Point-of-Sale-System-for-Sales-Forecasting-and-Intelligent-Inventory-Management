import argparse,json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from features_v2 import make_features,FEATURES
from models_v2 import build_xgboost,MultivariateLSTM
from intermittent import croston_sba,tsb
from train import metrics

def load_history(path):
    d=pd.read_csv(path,parse_dates=["date"])
    d=d.sort_values(["series_id","date"]).reset_index(drop=True)
    if d.empty or d.duplicated(["series_id","date"]).any():
        raise ValueError("Empty or duplicate history")
    if not np.isfinite(d.units).all() or (d.units<0).any():
        raise ValueError("Invalid demand")
    if d.groupby("series_id").date.diff().dropna().dt.total_seconds().ne(86400).any():
        raise ValueError("Non-contiguous history")
    if d.groupby("series_id").date.max().nunique()!=1:
        raise ValueError("Series must share end date")
    return d

def forecast(name,model,history,calendar,horizon):
    h=history.groupby("series_id",sort=False).tail(56).copy()
    last=h.groupby("series_id",sort=False).tail(1).copy()
    constant=None
    if name in ("croston_sba","tsb"):
        fn=croston_sba if name=="croston_sba" else tsb
        constant=history.groupby("series_id").units.apply(fn)
    output=[]
    cal=calendar.set_index("date")
    for date in pd.date_range(history.date.max()+pd.Timedelta(days=1),periods=horizon):
        if date not in cal.index:
            if name not in ("seasonal_naive","croston_sba","tsb"):
                raise ValueError(f"Calendar missing {date}; contextual model requires future calendar coverage")
            # These baselines do not consume calendar covariates.
            c={"event_name_1":"None","event_name_2":"None","snap_CA":0,"snap_TX":0,"snap_WI":0}
        else:
            c=cal.loc[date]
        future=last.copy()
        future["date"]=date
        future["units"]=0.
        for col in ("event_name_1","event_name_2"):
            future[col]=c[col] if pd.notna(c[col]) else "None"
        future["snap"]=future.state_id.map({s:c["snap_"+s] for s in ("CA","TX","WI")}).fillna(0)
        combined=pd.concat([h,future],ignore_index=True)
        f=make_features(combined)
        f=f[f.date.eq(date)].copy()
        if len(f)!=len(last): raise ValueError("Forecast coverage mismatch")
        if constant is not None: p=f.series_id.map(constant)
        elif name=="seasonal_naive": p=f.lag_7
        else: p=model.predict(f[FEATURES])
        if not np.isfinite(p).all(): raise ValueError("Nonfinite prediction")
        f["units"]=np.maximum(0,np.asarray(p))
        output.append(f[["series_id","date","units"]])
        h=pd.concat([h,f[history.columns]],ignore_index=True).groupby("series_id",sort=False).tail(56)
    return pd.concat(output,ignore_index=True)

def fit(name,model,history):
    if model is not None:
        f=make_features(history)
        model.fit(f[FEATURES],f.units)

def evaluate(name,model,history,actual,calendar,horizon):
    p=forecast(name,model,history,calendar,horizon)
    j=actual.merge(p,on=["series_id","date"],suffixes=("_actual","_pred"),validate="one_to_one")
    if len(j)!=len(actual) or len(j)!=len(p): raise ValueError("Evaluation coverage mismatch")
    return metrics(j.units_actual,j.units_pred)

def run(data,calendar_path,output,horizon=30,device="cuda",epochs=15,lstm=False):
    if horizon not in (7,14,30): raise ValueError("Invalid horizon")
    d=load_history(data)
    calendar=pd.read_csv(calendar_path,parse_dates=["date"])
    end=d.date.max()
    test_start=end-pd.Timedelta(days=horizon-1)
    val_start=test_start-pd.Timedelta(days=horizon)
    training=d[d.date<val_start]
    pretest=d[d.date<test_start]
    if training.empty or training.series_id.nunique()!=d.series_id.nunique() or training.groupby("series_id").size().min()<112:
        raise ValueError("Insufficient training history")
    factories={"seasonal_naive":lambda:None,"croston_sba":lambda:None,"tsb":lambda:None,
               "xgboost":lambda:build_xgboost(device)}
    if lstm: factories["lstm_v2"]=lambda:MultivariateLSTM(epochs=epochs,device=device)
    validation={}; test={}
    for name,factory in factories.items():
        print("Validation:",name,flush=True)
        model=factory();fit(name,model,training)
        validation[name]=evaluate(name,model,training,d[(d.date>=val_start)&(d.date<test_start)],calendar,horizon)
        print(validation[name],flush=True)
        del model
    best=min(validation,key=lambda n:validation[n]["MAE"])
    for name,factory in factories.items():
        print("Independent test:",name,flush=True)
        model=factory();fit(name,model,pretest)
        test[name]=evaluate(name,model,pretest,d[d.date>=test_start],calendar,horizon)
        print(test[name],flush=True)
        del model
    model=factories[best]();fit(best,model,d)
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    joblib.dump({"name":best,"model":model,"features":FEATURES,"version":2},out/"model.joblib")
    report={"selected":best,"validation":validation,"test":test[best],"test_all":test,
            "horizon":horizon,"series":int(d.series_id.nunique()),"validation_start":str(val_start.date()),
            "test_start":str(test_start.date()),"price_policy":"last observed price"}
    (out/"metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True);p.add_argument("--calendar",required=True)
    p.add_argument("--output",default="artifacts/m5_v2");p.add_argument("--horizon",type=int,default=30)
    p.add_argument("--device",choices=["cpu","cuda"],default="cuda")
    p.add_argument("--epochs",type=int,default=15);p.add_argument("--lstm",action="store_true")
    a=p.parse_args();run(a.data,a.calendar,a.output,a.horizon,a.device,a.epochs,a.lstm)
