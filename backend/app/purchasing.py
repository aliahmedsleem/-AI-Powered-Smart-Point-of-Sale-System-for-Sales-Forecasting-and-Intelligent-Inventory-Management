from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, String, Integer, Numeric, DateTime, select, update
from sqlalchemy.orm import Mapped, mapped_column, Session
from .database import Base, get_db
from .models import Product
from .inventory import StockMovement

class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(180))
    phone: Mapped[str] = mapped_column(String(80), default="")
    lead_days: Mapped[int] = mapped_column(Integer, default=7)

class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(12,2))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class SupplierInput(BaseModel):
    name: str = Field(min_length=1,max_length=180)
    phone: str = Field(default="",max_length=80)
    lead_days: int = Field(default=7,ge=1,le=365)

class PurchaseInput(BaseModel):
    supplier_id: int
    product_id: int
    quantity: int = Field(gt=0,le=1000000)
    unit_cost: Decimal = Field(ge=0,max_digits=12,decimal_places=2)

from .auth import authorize

router = APIRouter(dependencies=[Depends(authorize("admin","manager","inventory"))], prefix="/api/purchasing",tags=["purchasing"])

def supplier_data(s):
    return dict(id=s.id,name=s.name,phone=s.phone,lead_days=s.lead_days)

def purchase_data(p):
    return dict(id=p.id,supplier_id=p.supplier_id,product_id=p.product_id,quantity=p.quantity,unit_cost=float(p.unit_cost),status=p.status,created_at=p.created_at)

@router.get("/suppliers")
def suppliers(db: Session=Depends(get_db)):
    return [supplier_data(s) for s in db.scalars(select(Supplier).order_by(Supplier.name)).all()]

@router.post("/suppliers",status_code=201)
def add_supplier(payload: SupplierInput,db: Session=Depends(get_db)):
    s=Supplier(**payload.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return supplier_data(s)

@router.get("/orders")
def orders(db: Session=Depends(get_db)):
    return [purchase_data(p) for p in db.scalars(select(Purchase).order_by(Purchase.id.desc())).all()]

@router.post("/orders",status_code=201)
def add_order(payload: PurchaseInput,db: Session=Depends(get_db)):
    if not db.get(Supplier,payload.supplier_id) or not db.get(Product,payload.product_id):
        raise HTTPException(404,"Supplier or product not found")
    p=Purchase(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return purchase_data(p)

@router.post("/orders/{order_id}/receive")
def receive(order_id:int,db:Session=Depends(get_db)):
    p=db.get(Purchase,order_id)
    if not p:
        raise HTTPException(404,"Purchase not found")
    result=db.execute(update(Purchase).where(Purchase.id==order_id,Purchase.status=="pending").values(status="received"))
    if result.rowcount!=1:
        db.rollback()
        raise HTTPException(409,"Purchase already received or closed")
    db.execute(update(Product).where(Product.id==p.product_id).values(stock=Product.stock+p.quantity))
    db.add(StockMovement(product_id=p.product_id,quantity=p.quantity,reason=f"Purchase receipt #{p.id}"))
    db.commit()
    db.refresh(p)
    return purchase_data(p)
