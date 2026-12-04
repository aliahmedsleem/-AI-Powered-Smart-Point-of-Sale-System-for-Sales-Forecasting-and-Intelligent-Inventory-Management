"""Evaluate lead-time demand coverage, not a full inventory simulation."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from train_v2 import load_history,forecast
from calibrate_v2 import residuals

def run(data,calendar,residual_path,output,lead=7,holdout=30,fixed=5):
    if not 1<=lead<=holdout or fixed<0: raise ValueError("Invalid policy")
    d=load_history(data)
    cal=pd.read_csv(calendar,parse_dates=["date"])
    r=pd.read_csv(residual_path,parse_dates=["origin"])
    start=d.date.max()-pd.Timedelta(days=holdout-1)
    if r.empty or not r.model.eq("tsb").all() or not r.lead_days.eq(lead).all():
        raise ValueError("Calibration model or lead mismatch")
    if not np.isfinite(r.error).all() or r.duplicated(["series_id","origin"]).any():
        raise ValueError("Invalid calibration errors")
    if (r.origin+pd.Timedelta(days=lead)>=start).any():
        raise ValueError("Calibration overlaps test")
    if r.groupby("series_id").size().min()<20 or set(r.series_id)!=set(d.series_id):
        raise ValueError("Incomplete calibration")
    if r.sort_values("origin").groupby("series_id").origin.diff().dropna().dt.days.lt(lead).any():
        raise ValueError("Overlapping calibration windows")
    q=r.groupby("series_id").error.quantile(.95,interpolation="higher").clip(lower=0)
    rows=[]
    for offset in range(0,holdout-lead+1,lead):
        day=start+pd.Timedelta(days=offset)
        h=d[d.date<day]
        p=forecast("tsb",None,h,cal,lead)
        e=residuals(d,p,lead).set_index("series_id").error
        expected=p.groupby("series_id").units.sum()
        actual=expected+e
        for name,buffer in {"none":0,"fixed":fixed,"empirical":q}.items():
            target=np.ceil(expected+buffer)
            shortage=(actual-target).clip(lower=0)
            excess=(target-actual).clip(lower=0)
            rows.append(pd.DataFrame({"policy":name,"series_id":expected.index,"origin":day-pd.Timedelta(days=1),"covered":shortage.eq(0).values,"shortage":shortage.values,"excess":excess.values,"target":target.values}))
    detail=pd.concat(rows,ignore_index=True)
    summary={}
    for name,g in detail.groupby("policy"):
        summary[name]={"windows":len(g),"coverage":float(g.covered.mean()),"mean_shortage":float(g.shortage.mean()),"mean_excess":float(g.excess.mean()),"mean_target":float(g.target.mean())}
    report={"model":"tsb","lead_days":lead,"holdout_days":holdout,"fixed_buffer":fixed,"target_coverage":.95,"policies":summary}
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    detail.to_csv(out/"inventory_evaluation.csv",index=False)
    (out/"inventory_metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("data","calendar","residuals","output"): p.add_argument("--"+key,required=True)
    p.add_argument("--lead",type=int,default=7)
    p.add_argument("--holdout",type=int,default=30)
    p.add_argument("--fixed",type=int,default=5)
    a=p.parse_args()
    run(a.data,a.calendar,a.residuals,a.output,a.lead,a.holdout,a.fixed)
