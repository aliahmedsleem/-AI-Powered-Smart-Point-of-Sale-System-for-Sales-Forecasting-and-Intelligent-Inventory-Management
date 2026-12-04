from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, Numeric, String, DateTime, select, update, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from .database import Base, get_db
from .models import Sale, SaleItem, Product
from .inventory import StockMovement
from .auth import authorize, User

class SaleReturn(Base):
    __tablename__="sale_returns"
    id: Mapped[int]=mapped_column(primary_key=True)
    sale_id: Mapped[int]=mapped_column(ForeignKey("sales.id"),index=True)
    product_id: Mapped[int]=mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int]=mapped_column()
    amount: Mapped[Decimal]=mapped_column(Numeric(12,2))
    reason: Mapped[str]=mapped_column(String(200))
    username: Mapped[str]=mapped_column(String(80))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class ReturnInput(BaseModel):
    product_id:int
    quantity:int=Field(gt=0,le=1000000)
    reason:str=Field(min_length=3,max_length=200)

router=APIRouter(prefix="/api/sales",tags=["returns"])

@router.get("/{sale_id}/returns",dependencies=[Depends(authorize("admin","manager","cashier","analyst"))])
def list_returns(sale_id:int,db:Session=Depends(get_db)):
    return [dict(id=r.id,product_id=r.product_id,quantity=r.quantity,amount=float(r.amount),reason=r.reason) for r in db.scalars(select(SaleReturn).where(SaleReturn.sale_id==sale_id)).all()]

@router.post("/{sale_id}/returns",status_code=201)
def create_return(sale_id:int,data:ReturnInput,db:Session=Depends(get_db),user:User=Depends(authorize("admin","manager"))):
    # Acquire a write lock before checking prior returns, including on SQLite.
    locked=db.execute(update(Sale).where(Sale.id==sale_id).values(total=Sale.total))
    if locked.rowcount!=1: raise HTTPException(404,"Sale not found")
    item=db.scalar(select(SaleItem).where(SaleItem.sale_id==sale_id,SaleItem.product_id==data.product_id))
    if not item: raise HTTPException(404,"Product not in sale")
    previous=db.scalar(select(func.sum(SaleReturn.quantity)).where(SaleReturn.sale_id==sale_id,SaleReturn.product_id==data.product_id)) or 0
    if previous+data.quantity>item.quantity: raise HTTPException(409,"Return exceeds purchased quantity")
    r=SaleReturn(sale_id=sale_id,product_id=data.product_id,quantity=data.quantity,amount=item.unit_price*data.quantity,reason=data.reason,username=user.username)
    db.add(r)
    db.execute(update(Product).where(Product.id==data.product_id).values(stock=Product.stock+data.quantity))
    db.add(StockMovement(product_id=data.product_id,quantity=data.quantity,reason=f"Sale return #{sale_id}"))
    db.commit()
    db.refresh(r)
    return {"id":r.id,"amount":float(r.amount),"quantity":r.quantity}
