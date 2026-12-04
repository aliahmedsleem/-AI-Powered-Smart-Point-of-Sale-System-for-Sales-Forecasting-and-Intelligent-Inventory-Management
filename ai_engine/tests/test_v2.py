import numpy as np
import pandas as pd
import pytest
from features_v2 import make_features, FEATURES
from intermittent import croston_sba, tsb
from train_v2 import forecast

def history():
    return pd.DataFrame({"series_id":"a","date":pd.date_range("2020-01-01",periods=70),
        "units":np.arange(70,dtype=float),"sell_price":2.,"price_missing":0,
        "state_id":"CA","snap":0,"event_name_1":"None","event_name_2":"None"})

def test_causal_features():
    d=history()
    a=make_features(d)
    d.loc[69,"units"]=9999
    b=make_features(d)
    np.testing.assert_allclose(a[FEATURES],b[FEATURES])
    assert a.iloc[-1].lag_1==68
    assert len(FEATURES)==23

def test_gap_rejected():
    with pytest.raises(ValueError):
        make_features(history().drop(index=20))

def test_intermittent():
    assert croston_sba([0,0,0])==0
    assert tsb([0,0,0])==0
    assert croston_sba([2,0,2,0])>0
    assert tsb([2,0,2]+[0]*30)<tsb([2,0,2])
    with pytest.raises(ValueError): tsb([-1])

def test_recursive_seasonal():
    d=history()
    cal=pd.DataFrame({"date":pd.date_range(d.date.max()+pd.Timedelta(days=1),periods=14),
        "event_name_1":None,"event_name_2":None,"snap_CA":0,"snap_TX":0,"snap_WI":0})
    p=forecast("seasonal_naive",None,d,cal,14)
    np.testing.assert_allclose(p.units,np.tile(np.arange(63,70),2))
    assert len(p)==14
    extended=forecast("seasonal_naive",None,d,cal.iloc[:2],14)
    np.testing.assert_allclose(extended.units,p.units)
    assert len(forecast("tsb",None,d,cal.iloc[:2],14))==14
    with pytest.raises(ValueError,match="Calendar missing"):
        forecast("xgboost",None,d,cal.iloc[:0],14)
