from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
from app.auth import current_user, User
app.dependency_overrides[current_user] = lambda: User(id=1, username='test', role='admin')

def test_checkout_updates_stock_and_rejects_overselling():
    p = client.post("/api/products", json={"sku": str(uuid4()), "name": "Test product", "price": "10.00", "stock": 5})
    assert p.status_code == 201
    pid = p.json()["id"]
    order = client.post("/api/checkout", json={"items": [{"product_id": pid, "quantity": 2}, {"product_id": pid, "quantity": 1}]})
    assert order.status_code == 201
    assert float(order.json()["total"]) == 30
    assert next(p for p in client.get("/api/products").json() if p["id"] == pid)["stock"] == 2
    assert client.post("/api/checkout", json={"items": [{"product_id": pid, "quantity": 3}]}).status_code == 409
    assert next(p for p in client.get("/api/products").json() if p["id"] == pid)["stock"] == 2
