from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.auth import current_user, User

def test_partial_return():
    old=app.dependency_overrides.get(current_user)
    app.dependency_overrides[current_user]=lambda:User(id=1,username="test",role="admin")
    try:
        c=TestClient(app)
        p=c.post("/api/products",json={"sku":uuid4().hex,"name":"Return test","price":10,"stock":5}).json()
        sale=c.post("/api/checkout",json={"items":[{"product_id":p["id"],"quantity":3}]}).json()
        url=f"/api/sales/{sale['id']}/returns"
        data={"product_id":p["id"],"quantity":2,"reason":"Customer return"}
        r=c.post(url,json=data)
        assert r.status_code==201
        assert r.json()["amount"]==20
        assert c.post(url,json=data).status_code==409
        assert next(x["stock"] for x in c.get("/api/products").json() if x["id"]==p["id"])==4
    finally:
        if old is None: app.dependency_overrides.pop(current_user,None)
        else: app.dependency_overrides[current_user]=old
