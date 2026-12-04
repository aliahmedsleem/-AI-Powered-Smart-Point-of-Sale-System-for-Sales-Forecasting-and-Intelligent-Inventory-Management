import pandas as pd
import pytest
from features import make_features,validate
from train import recursive,metrics

def sample():
    return pd.DataFrame({"series_id":"a","date":pd.date_range("2024-01-01",periods=70),"units":range(70)})

def test_no_current_target_leakage():
    a=sample()
    f=make_features(a)
    a.loc[69,"units"]=99999
    g=make_features(a)
    assert f.iloc[-1].lag_1==68
    assert f.iloc[-1].mean_7==g.iloc[-1].mean_7

def test_recursive_seasonal_baseline():
    a=validate(sample())
    result=recursive(None,a,pd.date_range("2024-03-11",periods=14))
    assert result.units.tolist()==list(range(63,70))*2

def test_missing_day_rejected():
    with pytest.raises(ValueError): validate(sample().drop(index=5))

def test_zero_wape():
    assert metrics([0,0],[1,0])["WAPE"] is None
