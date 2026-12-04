import csv
import json
from datetime import date,timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.auth import current_user,User
import pytest

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv("POS_FORECAST_DIR",str(tmp_path))
    old=app.dependency_overrides.copy()
    app.dependency_overrides[current_user]=lambda:User(id=1,username="test",role="admin")
    try:
        yield TestClient(app),tmp_path
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(old)

def artifacts(path,series):
    (path/"metrics.json").write_text(json.dumps({"selected":"tsb","test":{"MAE":1,"WAPE":.2}}))
    with (path/"forecast.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["series_id","date","predicted_units"])
        w.writerow([series,date.today().isoformat(),3])

def test_missing_artifacts(client):
    c,p=client
    assert c.get("/api/forecasts/results").status_code==404

def test_academic_forecasts_rejected(client):
    c,p=client
    artifacts(p,"HOBBIES_1_001_CA_1_evaluation")
    assert c.get("/api/forecasts/results").status_code==422

def test_calibration_model_mismatch(client):
    c,p=client
    artifacts(p,"pos:1")
    with (p/"residuals.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["series_id","origin","lead_days","error","model"])
        w.writerow(["pos:1",(date.today()-timedelta(days=10)).isoformat(),7,2,"xgboost"])
    assert c.get("/api/forecasts/results").status_code==422
