from __future__ import annotations

import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Product, Sale, SaleItem
from .schemas import CheckoutRequest, ProductCreate, ProductUpdate, ProductOut, SaleOut

from .inventory import router as inventory_router, StockMovement

from .purchasing import router as purchasing_router

from .auth import router as auth_router, bootstrap_admin, authorize

from .returns import router as returns_router, SaleReturn

Base.metadata.create_all(bind=engine)
bootstrap_admin()

app = FastAPI(title="Aster Smart POS API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"],
)


app.include_router(auth_router)
app.include_router(returns_router)
from .forecasting import router as forecasting_router
app.include_router(forecasting_router)
app.include_router(inventory_router)
app.include_router(purchasing_router)

@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/products", dependencies=[Depends(authorize("admin","manager","cashier","inventory","analyst"))], response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    return db.scalars(select(Product).order_by(Product.name)).all()


@app.post("/api/products", dependencies=[Depends(authorize("admin","manager","inventory"))], response_model=ProductOut, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    product = Product(**payload.model_dump())
    db.add(product)
    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU already exists")
    return product


@app.post("/api/checkout", dependencies=[Depends(authorize("admin","manager","cashier"))], response_model=SaleOut, status_code=201)
def checkout(payload: CheckoutRequest, db: Session = Depends(get_db)):
    grouped = defaultdict(int)
    for item in payload.items:
        grouped[item.product_id] += item.quantity

    # PostgreSQL locks product rows until transaction end, preventing concurrent overselling.
    # SQLite serializes writes differently and is intended for single-user development only.
    products = db.scalars(
        select(Product).where(Product.id.in_(sorted(grouped))).order_by(Product.id).with_for_update()
    ).all()
    by_id = {p.id: p for p in products}
    if len(by_id) != len(grouped):
        raise HTTPException(status_code=404, detail="Product not found")

    sale = Sale(total=Decimal("0.00"), payment_method=payload.payment_method)
    for product_id, quantity in grouped.items():
        product = by_id[product_id]
        if product.stock < quantity:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for {product.name}")
        changed = db.execute(update(Product).where(Product.id == product_id, Product.stock >= quantity).values(stock=Product.stock - quantity))
        if changed.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail=f'Insufficient stock for {product.name}')
        db.add(StockMovement(product_id=product_id, quantity=-quantity, reason='POS sale'))
        line_total = product.price * quantity
        sale.total += line_total
        sale.items.append(SaleItem(
            product_id=product.id,
            product_name=product.name,
            quantity=quantity,
            unit_price=product.price,
            line_total=line_total,
        ))
    db.add(sale)
    db.commit()
    db.refresh(sale)
    return sale


@app.get("/api/sales", dependencies=[Depends(authorize("admin","manager","cashier","analyst"))], response_model=list[SaleOut])
def list_sales(db: Session = Depends(get_db)):
    return db.scalars(select(Sale).order_by(Sale.created_at.desc()).limit(50)).unique().all()


@app.get("/api/dashboard", dependencies=[Depends(authorize("admin","manager","analyst"))])
def dashboard(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=7)
    sale_count = db.scalar(select(func.count(Sale.id))) or 0
    revenue = db.scalar(select(func.sum(Sale.total))) or Decimal(0)
    refunds = db.scalar(select(func.sum(SaleReturn.amount))) or Decimal(0)
    revenue -= refunds
    product_count = db.scalar(select(func.count(Product.id))) or 0
    low_stock = db.scalars(select(Product).where(Product.stock <= Product.reorder_level).order_by(Product.stock)).all()
    sales = db.scalars(select(Sale).where(Sale.created_at >= start)).all()
    by_day = defaultdict(lambda: {"revenue": 0.0, "orders": 0})
    for sale in sales:
        key = sale.created_at.date().isoformat()
        by_day[key]["revenue"] += float(sale.total)
        by_day[key]["orders"] += 1
    for refund in db.scalars(select(SaleReturn).where(SaleReturn.created_at >= start)).all():
        by_day[refund.created_at.date().isoformat()]['revenue'] -= float(refund.amount)
    chart = [{"date": (now.date() - timedelta(days=i)).isoformat(), **by_day[(now.date() - timedelta(days=i)).isoformat()]} for i in range(6, -1, -1)]
    return {
        "revenue": float(revenue),
        "orders": sale_count,
        "products": product_count,
        "low_stock_count": len(low_stock),
        "low_stock": [{"id": p.id, "name": p.name, "sku": p.sku, "stock": p.stock, "reorder_level": p.reorder_level} for p in low_stock[:8]],
        "sales_chart": chart,
        "is_demo": False,
    }



@app.put("/api/products/{product_id}", dependencies=[Depends(authorize("admin","manager","inventory"))], response_model=ProductOut)
def edit_product(product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "SKU already exists")
    return product
