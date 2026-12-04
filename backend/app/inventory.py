from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import ForeignKey, String, Integer, DateTime, select, update
from sqlalchemy.orm import Mapped, mapped_column, Session
from .database import Base, get_db
from .models import Product

class StockMovement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class Adjustment(BaseModel):
    quantity: int = Field(ge=-1000000, le=1000000)
    reason: str = Field(min_length=3, max_length=200)

class MovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int
    quantity: int
    reason: str
    created_at: datetime

from .auth import authorize

router = APIRouter(dependencies=[Depends(authorize("admin","manager","inventory"))], prefix="/api/inventory", tags=["inventory"])

@router.post("/{product_id}/adjust", response_model=MovementOut, status_code=201)
def adjust(product_id: int, payload: Adjustment, db: Session = Depends(get_db)):
    if not payload.quantity:
        raise HTTPException(422, "Quantity must not be zero")
    if not db.get(Product, product_id):
        raise HTTPException(404, "Product not found")
    result = db.execute(update(Product).where(Product.id == product_id, Product.stock + payload.quantity >= 0).values(stock=Product.stock + payload.quantity))
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Insufficient stock")
    movement = StockMovement(product_id=product_id, quantity=payload.quantity, reason=payload.reason)
    db.add(movement)
    db.commit()
    db.refresh(movement)
    return movement

@router.get("/movements", response_model=list[MovementOut])
def movements(db: Session = Depends(get_db)):
    return db.scalars(select(StockMovement).order_by(StockMovement.id.desc()).limit(100)).all()
