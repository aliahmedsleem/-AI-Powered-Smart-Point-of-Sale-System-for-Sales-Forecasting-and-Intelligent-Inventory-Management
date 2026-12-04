from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
from app.auth import current_user, User
app.dependency_overrides[current_user] = lambda: User(id=1, username='test', role='admin')

def test_adjustment():
    p = client.post("/api/products", json={"sku":str(uuid4()),"name":"Inventory test","price":10,"stock":2}).json()
    url = f"/api/inventory/{p['id']}/adjust"
    assert client.post(url,json={"quantity":5,"reason":"Supplier delivery"}).status_code == 201
    assert client.post(url,json={"quantity":-8,"reason":"Correction"}).status_code == 409
    assert client.post(url,json={"quantity":0,"reason":"Correction"}).status_code == 422
    assert any(m["product_id"] == p["id"] and m["quantity"] == 5 for m in client.get("/api/inventory/movements").json())
