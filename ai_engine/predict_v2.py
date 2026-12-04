import argparse,json
from pathlib import Path
import joblib
import pandas as pd
from train_v2 import load_history,forecast

def run(data,calendar,artifact,output,horizon):
    if horizon not in (7,14,30): raise ValueError("Invalid horizon")
    bundle=joblib.load(artifact) # trusted local artifacts only
    if bundle.get("version")!=2: raise ValueError("Expected V2 artifact")
    d=load_history(data)
    p=forecast(bundle["name"],bundle["model"],d,pd.read_csv(calendar,parse_dates=["date"]),horizon)
    p=p.rename(columns={"units":"predicted_units"})
    p["model"]=bundle["name"]
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    p.to_csv(output,index=False)
    print(json.dumps({"rows":len(p),"model":bundle["name"],"horizon":horizon}))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True);p.add_argument("--calendar",required=True)
    p.add_argument("--artifact",default="artifacts/m5_v2/model.joblib")
    p.add_argument("--output",default="artifacts/m5_v2/forecast.csv")
    p.add_argument("--horizon",type=int,default=30)
    a=p.parse_args();run(a.data,a.calendar,a.artifact,a.output,a.horizon)
