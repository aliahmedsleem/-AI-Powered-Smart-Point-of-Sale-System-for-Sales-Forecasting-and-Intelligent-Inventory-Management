from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
from app.auth import current_user, User
app.dependency_overrides[current_user] = lambda: User(id=1, username='test', role='admin')

def test_purchase_receipt():
    p=client.post("/api/products",json={"sku":str(uuid4()),"name":"Purchase test","price":20,"stock":2}).json()
    s=client.post("/api/purchasing/suppliers",json={"name":"Test supplier","lead_days":4}).json()
    r=client.post("/api/purchasing/orders",json={"supplier_id":s["id"],"product_id":p["id"],"quantity":5,"unit_cost":10})
    assert r.status_code==201
    def stock():
        return next(x["stock"] for x in client.get("/api/products").json() if x["id"]==p["id"])
    assert stock()==2
    url=f"/api/purchasing/orders/{r.json()['id']}/receive"
    assert client.post(url).status_code==200
    assert stock()==7
    assert client.post(url).status_code==409
    assert stock()==7
