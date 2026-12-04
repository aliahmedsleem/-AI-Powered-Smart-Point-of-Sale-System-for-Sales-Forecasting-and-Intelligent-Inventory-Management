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
    output=[]
    for pid,days in grouped.items():
        p=db.get(Product,pid)
        if not p: continue
        days.sort(key=lambda d:d["date"])
        if len({d["date"] for d in days})!=len(days): raise HTTPException(422,"Duplicate forecast dates")
        pending=db.scalar(select(func.sum(Purchase.quantity)).where(Purchase.product_id==pid,Purchase.status=="pending")) or 0
        lead=db.scalar(select(func.max(Supplier.lead_days)).join(Purchase,Purchase.supplier_id==Supplier.id).where(Purchase.product_id==pid))
        demand=sum(d["units"] for d in days[:lead]) if lead and len(days)>=lead and days[0]["date"]==date.today().isoformat() and all(date.fromisoformat(d["date"])==date.today()+timedelta(days=i) for i,d in enumerate(days[:lead])) else None
        reorder=math.ceil(demand)+p.reorder_level if demand is not None else None
        output.append({"id":pid,"name":p.name,"stock":p.stock,"incoming":pending,"lead_days":lead,"forecast":days,"reorder_point":reorder,"suggested_order":max(0,reorder-p.stock-pending) if reorder is not None else None})
    return {"metrics":report,"products":output}
