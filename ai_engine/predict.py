import argparse,json
from pathlib import Path
import joblib
import pandas as pd
from features import validate
from train import recursive

def predict(data,artifact,output,horizon):
    if horizon not in (7,14,30): raise ValueError("Horizon must be 7, 14 or 30")
    history=validate(pd.read_csv(data))
    bundle=joblib.load(artifact) # Only load locally trained trusted artifacts.
    dates=pd.date_range(history.date.max()+pd.Timedelta(days=1),periods=horizon)
    result=recursive(bundle["model"],history,dates)
    result=result.rename(columns={"units":"predicted_units"})
    result["model"]=bundle["name"]
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    result.to_csv(output,index=False)
    print(json.dumps({"rows":len(result),"model":bundle["name"],"horizon":horizon}))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--artifact",default="artifacts/model.joblib");p.add_argument("--output",default="artifacts/forecast.csv");p.add_argument("--horizon",type=int,default=30)
    a=p.parse_args();predict(a.data,a.artifact,a.output,a.horizon)
