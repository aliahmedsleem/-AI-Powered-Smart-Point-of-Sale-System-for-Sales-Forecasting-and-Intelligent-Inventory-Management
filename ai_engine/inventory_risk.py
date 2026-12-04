"""Empirical lead-time residual calibration from out-of-sample forecast windows."""
import math
import numpy as np

def replenishment(predicted_daily, historical_errors, stock, incoming=0, reserved=0,
                  service_level=.95):
    """Errors are actual minus predicted cumulative demand over matching lead-time windows.
    Returns an empirical planning estimate, not a guaranteed service level.
    """
    demand=np.asarray(predicted_daily,dtype=float)
    errors=np.asarray(historical_errors,dtype=float)
    if demand.ndim!=1 or not demand.size or not np.isfinite(demand).all() or (demand<0).any():
        raise ValueError("Invalid lead-time forecast")
    if errors.ndim!=1 or errors.size<20 or not np.isfinite(errors).all():
        raise ValueError("At least 20 finite calibration windows required")
    if not .5<service_level<1: raise ValueError("Invalid service level")
    if any(not math.isfinite(x) or x<0 or int(x)!=x for x in (stock,incoming,reserved)):
        raise ValueError("Invalid inventory quantities")
    expected=float(demand.sum())
    lower=max(0.,expected+float(np.quantile(errors,1-service_level,method="lower")))
    upper=max(expected,expected+float(np.quantile(errors,service_level,method="higher")))
    safety=max(0,math.ceil(upper)-math.ceil(expected))
    reorder=math.ceil(upper)
    position=stock+incoming-reserved
    return {"expected_demand":expected,"lower_demand":lower,"upper_demand":upper,
            "safety_stock":safety,"reorder_point":reorder,"inventory_position":position,
            "suggested_order":max(0,reorder-position),"calibration_windows":int(errors.size),
            "target_service_level":service_level}
