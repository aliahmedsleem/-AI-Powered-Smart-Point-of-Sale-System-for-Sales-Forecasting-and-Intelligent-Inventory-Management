from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
from app.auth import current_user, User
app.dependency_overrides[current_user] = lambda: User(id=1, username='test', role='admin')


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_empty_checkout_rejected():
    result = client.post("/api/checkout", json={"items": [], "payment_method": "cash"})
    assert result.status_code == 422


def test_negative_product_stock_rejected():
    result = client.post("/api/products", json={"sku": "TEST-NO-STOCK", "name": "Invalid", "price": 1, "stock": -1})
    assert result.status_code == 422
