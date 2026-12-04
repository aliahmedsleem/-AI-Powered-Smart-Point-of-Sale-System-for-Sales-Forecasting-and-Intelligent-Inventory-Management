import pytest
from inventory_risk import replenishment

def test_replenishment():
    r=replenishment([2,3,5],[4]*20,stock=5,incoming=2,reserved=1)
    assert r["reorder_point"]==14
    assert r["safety_stock"]==4
    assert r["inventory_position"]==6
    assert r["suggested_order"]==8

def test_no_order_and_invalid_calibration():
    assert replenishment([2],[-1]*20,stock=5)["suggested_order"]==0
    with pytest.raises(ValueError): replenishment([2],[1],stock=0)
    with pytest.raises(ValueError): replenishment([-2],[1]*20,stock=0)
