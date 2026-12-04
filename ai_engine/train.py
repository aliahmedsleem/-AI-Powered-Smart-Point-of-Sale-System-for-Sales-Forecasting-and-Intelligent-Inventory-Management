import argparse,json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error,mean_squared_error
from xgboost import XGBRegressor
from features import validate,make_features,FEATURES

def metrics(y,p):
    y=np.asarray(y);p=np.maximum(0,np.asarray(p))
    return {"MAE":float(mean_absolute_error(y,p)),"RMSE":float(np.sqrt(mean_squared_error(y,p))),"WAPE":float(np.abs(y-p).sum()/np.abs(y).sum()) if np.abs(y).sum() else None,"bias":float(np.mean(p-y))}

def recursive(model,history,days):
    history=history.sort_values(['series_id','date']).groupby('series_id',group_keys=False).tail(28).copy()
    output=[]
    for date in days:
        latest=history.groupby("series_id").tail(1)
        future=pd.DataFrame({"series_id":latest.series_id.values,"date":date,"units":0.0})
        combined=pd.concat([history,future],ignore_index=True)
        rows=make_features(combined)
        rows=rows[rows.date==date].copy()
        rows["units"]=np.maximum(0,model.predict_history(history,rows.series_id) if hasattr(model,'predict_history') else model.predict(rows[FEATURES]) if model is not None else rows.lag_7)
        output.append(rows[["series_id","date","units"]])
        history=pd.concat([history,output[-1]],ignore_index=True).groupby('series_id',group_keys=False).tail(28)
    return pd.concat(output,ignore_index=True)

def train(csv,output,horizon=30,lstm=False,epochs=15):
    if horizon not in (7,14,30): raise ValueError('Invalid horizon')
    raw=validate(pd.read_csv(csv))
    end=raw.date.max()
    test_start=end-pd.Timedelta(days=horizon-1)
    val_start=test_start-pd.Timedelta(days=horizon)
    training=raw[raw.date<val_start]
    if training.groupby("series_id").size().min()<56 or training.empty:
        raise ValueError("Insufficient history")
    models={"seasonal_naive":None,"random_forest":RandomForestRegressor(n_estimators=100,min_samples_leaf=3,n_jobs=-1,random_state=42),"xgboost":XGBRegressor(n_estimators=250,max_depth=6,learning_rate=.05,n_jobs=4,random_state=42)}
    if lstm:
        from lstm_model import LSTMForecaster
        models['lstm']=LSTMForecaster(epochs=epochs)
    def fit(model,history):
        if hasattr(model,'fit_history'): model.fit_history(history)
        elif model is not None:
            f=make_features(history);model.fit(f[FEATURES],f.units)
    def evaluate(model,history,start):
        dates=pd.date_range(start,periods=horizon)
        pred=recursive(model,history,dates)
        actual=raw[raw.date.isin(dates)]
        joined=actual.merge(pred,on=["series_id","date"],suffixes=("_actual","_pred"),validate="one_to_one")
        if len(joined)!=len(actual) or len(joined)!=len(pred):
            raise ValueError("Evaluation coverage mismatch")
        return metrics(joined.units_actual,joined.units_pred)
    scores={}
    for name,model in models.items():
        print(f'Training {name}',flush=True)
        fit(model,training)
        scores[name]=evaluate(model,training,val_start)
        print(name,scores[name],flush=True)
    best=min(scores,key=lambda n:scores[n]["MAE"])
    pretest=raw[raw.date<test_start]
    model=models[best]
    fit(model,pretest)
    test=evaluate(model,pretest,test_start)
    fit(model,raw)
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    joblib.dump({"model":model,"name":best,"features":FEATURES},out/"model.joblib")
    report={"selected":best,"validation":scores,"test":test,"horizon":horizon,"series":int(raw.series_id.nunique()),"train_end":str(val_start.date()-pd.Timedelta(days=1)),"validation_start":str(val_start.date()),"test_start":str(test_start.date())}
    (out/"metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--output",default="artifacts");p.add_argument("--horizon",type=int,default=30)
    p.add_argument('--lstm',action='store_true');p.add_argument('--epochs',type=int,default=15)
    a=p.parse_args();train(a.data,a.output,a.horizon,a.lstm,a.epochs)
