import os, hashlib, hmac, secrets, time, base64, json
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import String, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, Session
from .database import Base, get_db, SessionLocal

class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    username: Mapped[str]=mapped_column(String(80),unique=True)
    password_hash: Mapped[str]=mapped_column(String(200))
    role: Mapped[str]=mapped_column(String(30))

SECRET=os.getenv("POS_SESSION_SECRET") or secrets.token_hex(32)
ROLES={"admin","manager","cashier","inventory","analyst"}

def hash_password(password):
    salt=secrets.token_hex(16)
    return salt+":"+hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

def verify(password, stored):
    salt,digest=stored.split(":")
    actual=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
    return hmac.compare_digest(actual,digest)

def token(user):
    body=base64.urlsafe_b64encode(json.dumps({"sub":user.id,"exp":int(time.time())+28800,"ver":hashlib.sha256(user.password_hash.encode()).hexdigest()}).encode()).decode()
    return body+"."+hmac.new(SECRET.encode(),body.encode(),hashlib.sha256).hexdigest()

def current_user(request:Request,db:Session=Depends(get_db)):
    try:
        scheme,value=request.headers.get("Authorization","").split(" ",1)
        body,sig=value.split(".")
        if scheme.lower()!="bearer" or not hmac.compare_digest(sig,hmac.new(SECRET.encode(),body.encode(),hashlib.sha256).hexdigest()):
            raise ValueError()
        data=json.loads(base64.urlsafe_b64decode(body))
        if data["exp"]<=time.time(): raise ValueError()
        user=db.get(User,data["sub"])
        if not user or data.get('ver')!=hashlib.sha256(user.password_hash.encode()).hexdigest(): raise ValueError()
        return user
    except (ValueError,KeyError,TypeError):
        raise HTTPException(401,"Authentication required")

def authorize(*roles):
    def check(user:User=Depends(current_user)):
        if user.role not in roles: raise HTTPException(403,"Permission denied")
        return user
    return check

class Login(BaseModel):
    username:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=1,max_length=256)

class NewUser(Login):
    password:str=Field(min_length=12,max_length=256)
    role:str

router=APIRouter(prefix="/api/auth",tags=["authentication"])

@router.post("/login")
def login(data:Login,db:Session=Depends(get_db)):
    user=db.scalar(select(User).where(User.username==data.username.strip().lower()))
    if not user or not verify(data.password,user.password_hash):
        raise HTTPException(401,"Invalid credentials")
    return {"token":token(user),"username":user.username,"role":user.role}

@router.get("/me")
def me(user:User=Depends(current_user)):
    return {"username":user.username,"role":user.role}

@router.post("/users",status_code=201)
def create_user(data:NewUser,db:Session=Depends(get_db),admin:User=Depends(authorize("admin"))):
    name=data.username.strip().lower()
    if not name or data.role not in ROLES: raise HTTPException(422,"Invalid username or role")
    if db.scalar(select(User).where(User.username==name)): raise HTTPException(409,"Username exists")
    user=User(username=name,password_hash=hash_password(data.password),role=data.role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,'Username exists')
    return {"username":name,"role":data.role}

def bootstrap_admin():
    password=os.getenv("POS_ADMIN_PASSWORD")
    if not password: return
    if len(password)<12: raise RuntimeError("POS_ADMIN_PASSWORD must have at least 12 characters")
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.role=="admin")):
            db.add(User(username="admin",password_hash=hash_password(password),role="admin"))
            db.commit()

@router.get("/users")
def list_users(db:Session=Depends(get_db),admin:User=Depends(authorize("admin"))):
    return [{"id":u.id,"username":u.username,"role":u.role} for u in db.scalars(select(User).order_by(User.username)).all()]

class PasswordReset(BaseModel):
    password:str=Field(min_length=12,max_length=256)

@router.post("/users/{user_id}/password")
def reset_password(user_id:int,data:PasswordReset,db:Session=Depends(get_db),admin:User=Depends(authorize("admin"))):
    user=db.get(User,user_id)
    if not user: raise HTTPException(404,"User not found")
    user.password_hash=hash_password(data.password)
    db.commit()
    return {"status":"updated"}
