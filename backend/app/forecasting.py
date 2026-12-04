import csv, json, os, io
from pathlib import Path
from datetime import date, timedelta
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .database import get_db
from .models import Product, Sale, SaleItem
from .purchasing import Purchase, Supplier
from .auth import authorize

router=APIRouter(prefix="/api/forecasts",dependencies=[Depends(authorize("admin","manager","analyst"))])
def artifact_dir():
    return Path(os.getenv("POS_FORECAST_DIR","forecast_artifacts"))

@router.get("/export")
def export_sales(db:Session=Depends(get_db)):
    rows=db.execute(select(SaleItem.product_id,Sale.created_at,SaleItem.quantity).join(Sale,Sale.id==SaleItem.sale_id)).all()
    daily=defaultdict(int)
    first={}
    today=date.today()
    for pid,stamp,qty in rows:
        day=stamp.date()
        if day>=today: continue
        daily[pid,day]+=qty
        first[pid]=min(first.get(pid,day),day)
    buffer=io.StringIO()
    writer=csv.writer(buffer)
    writer.writerow(["series_id","date","units"])
    for pid,start in sorted(first.items()):
        for offset in range((today-start).days):
            day=start+timedelta(days=offset)
            writer.writerow([f"pos:{pid}",day.isoformat(),daily[pid,day]])
    return StreamingResponse(iter([buffer.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=pos_sales.csv"})

@router.get("/status")
def status():
    available=(artifact_dir()/"forecast.csv").is_file() and (artifact_dir()/"metrics.json").is_file()
    return {"available":available,"message":"Forecast artifacts available for validation." if available else "Train on exported POS history and publish forecast.csv and metrics.json."}

@router.get("/results")
def results(db:Session=Depends(get_db)):
    try:
        report=json.loads((artifact_dir()/"metrics.json").read_text())
        with (artifact_dir()/"forecast.csv").open(newline="") as f:
            rows=list(csv.DictReader(f))
    except (OSError,ValueError):
        raise HTTPException(404,"No forecast artifacts available")
    if not rows or any(not r.get("series_id","").startswith("pos:") for r in rows):
        raise HTTPException(422,"Only POS product forecasts are accepted")
    import math
    grouped=defaultdict(list)
    try:
        for r in rows:
            pid=int(r["series_id"].split(":")[1])
            day=date.fromisoformat(r["date"])
            units=float(r["predicted_units"])
            if not math.isfinite(units) or units<0: raise ValueError()
            if day>=date.today(): grouped[pid].append({"date":day.isoformat(),"units":units})
    except (KeyError,ValueError):
        raise HTTPException(422,"Invalid forecast data")
    calibration=defaultdict(dict)
    path=artifact_dir()/"residuals.csv"
    if path.is_file():
        try:
            with path.open(newline="") as stream:
                for row in csv.DictReader(stream):
                    sid=row["series_id"]
                    if not sid.startswith("pos:") or row["model"]!=report["selected"]:
                        raise ValueError("Calibration source or model mismatch")
                    lead_days=int(row["lead_days"])
                    origin=date.fromisoformat(row["origin"])
                    error=float(row["error"])
                    if not 1<=lead_days<=30 or not math.isfinite(error) or origin+timedelta(days=lead_days)>=date.today():
                        raise ValueError("Invalid calibration window")
                    key=(int(sid.split(":")[1]),lead_days)
                    if origin in calibration[key]: raise ValueError("Duplicate calibration origin")
                    calibration[key][origin]=error
        except (OSError,KeyError,ValueError):
            raise HTTPException(422,"Invalid POS calibration artifacts")
    output=[]
    for pid,days in grouped.items():
        p=db.get(Product,pid)
        if not p: continue
        days.sort(key=lambda d:d["date"])
        if len({d["date"] for d in days})!=len(days): raise HTTPException(422,"Duplicate forecast dates")
        pending=db.scalar(select(func.sum(Purchase.quantity)).where(Purchase.product_id==pid,Purchase.status=="pending")) or 0
        lead=db.scalar(select(func.max(Supplier.lead_days)).join(Purchase,Purchase.supplier_id==Supplier.id).where(Purchase.product_id==pid))
        demand=sum(d["units"] for d in days[:lead]) if lead and len(days)>=lead and days[0]["date"]==date.today().isoformat() and all(date.fromisoformat(d["date"])==date.today()+timedelta(days=i) for i,d in enumerate(days[:lead])) else None
        samples=calibration.get((pid,lead),{})
        origins=sorted(samples)
        nonoverlap=all((b-a).days>=lead for a,b in zip(origins,origins[1:])) if lead else False
        calibrated=demand is not None and len(samples)>=20 and nonoverlap
        safety=p.reorder_level
        if calibrated:
            errors=sorted(samples.values())
            q=errors[math.ceil(.95*(len(errors)-1))]
            safety=max(0,math.ceil(max(demand,demand+q))-math.ceil(demand))
        reorder=math.ceil(demand)+safety if demand is not None else None
        output.append({"id":pid,"name":p.name,"stock":p.stock,"incoming":pending,"lead_days":lead,"forecast":days,"reorder_point":reorder,"expected_demand":demand,"safety_stock":safety if demand is not None else None,"risk_method":"empirical" if calibrated else "configured_buffer" if demand is not None else "unavailable","calibration_windows":len(samples),"suggested_order":max(0,reorder-p.stock-pending) if reorder is not None else None})
    return {"metrics":report,"products":output}

@router.get("/benchmark")
def benchmark():
    root=Path(os.getenv("POS_BENCHMARK_DIR","benchmark_artifacts"))
    try:
        report=json.loads((root/"metrics.json").read_text())
    except (OSError,ValueError):
        raise HTTPException(404,"Academic benchmark not published")
    import math
    try:
        if report["selected"] not in report["validation"] or report["selected"] not in report["test_all"]:
            raise ValueError()
        for scores in (report["validation"],report["test_all"]):
            for m in scores.values():
                for key in ("MAE","RMSE","WAPE","bias"):
                    if m[key] is None and key=="WAPE": continue
                    if not math.isfinite(m[key]) or (key!="bias" and m[key]<0): raise ValueError()
        if report["series"]<1 or report["horizon"] not in (7,14,30): raise ValueError()
    except (KeyError,TypeError,ValueError):
        raise HTTPException(422,"Invalid benchmark report")
    return {"scope":"academic","dataset":"M5","metrics":report}

@router.get("/benchmark/inventory")
def inventory_benchmark():
    import math
    root=Path(os.getenv("POS_BENCHMARK_DIR","benchmark_artifacts"))
    try:
        report=json.loads((root/"inventory_metrics.json").read_text())
    except (OSError,ValueError):
        raise HTTPException(404,"Inventory evaluation not published")
    try:
        if report["model"]!="tsb" or set(report["policies"])!={"none","fixed","empirical"}:
            raise ValueError()
        for m in report["policies"].values():
            if not 0<=m["coverage"]<=1 or m["windows"]<1: raise ValueError()
            for key in ("mean_shortage","mean_excess","mean_target"):
                if not math.isfinite(m[key]) or m[key]<0: raise ValueError()
        if not 1<=report["lead_days"]<=report["holdout_days"] or report["fixed_buffer"]<0: raise ValueError()
    except (KeyError,TypeError,ValueError):
        raise HTTPException(422,"Invalid inventory evaluation")
    return {"scope":"academic","metrics":report}
