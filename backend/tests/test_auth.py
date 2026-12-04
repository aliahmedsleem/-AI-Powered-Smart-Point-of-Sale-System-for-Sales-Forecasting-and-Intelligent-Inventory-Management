from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.auth import current_user, User, hash_password
from app.database import SessionLocal

def test_authentication_and_roles():
    override=app.dependency_overrides.pop(current_user,None)
    name="cashier-"+uuid4().hex
    password="Test-only-password-123"
    try:
        with SessionLocal() as db:
            user=User(username=name,password_hash=hash_password(password),role="cashier")
            db.add(user)
            db.commit()
            uid=user.id
        client=TestClient(app)
        assert client.get("/api/products").status_code==401
        assert client.post("/api/auth/login",json={"username":name,"password":"wrong"}).status_code==401
        response=client.post("/api/auth/login",json={"username":name,"password":password})
        assert response.status_code==200
        headers={"Authorization":"Bearer "+response.json()["token"]}
        assert client.get("/api/products",headers=headers).status_code==200
        assert client.get("/api/auth/users",headers=headers).status_code==403
        assert client.get("/api/purchasing/orders",headers=headers).status_code==403
        with SessionLocal() as db:
            db.get(User,uid).password_hash=hash_password("Changed-test-password-123")
            db.commit()
        assert client.get("/api/auth/me",headers=headers).status_code==401
    finally:
        if override is not None:
            app.dependency_overrides[current_user]=override
