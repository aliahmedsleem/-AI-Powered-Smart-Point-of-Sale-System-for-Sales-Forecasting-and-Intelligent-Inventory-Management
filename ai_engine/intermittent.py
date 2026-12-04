"""Intermittent demand baselines fitted only on observed history."""
import numpy as np

def croston_sba(values, alpha=.1):
    if not 0<alpha<=1: raise ValueError("Invalid alpha")
    x=np.asarray(values,dtype=float)
    if not np.isfinite(x).all() or (x<0).any(): raise ValueError("Invalid demand")
    nz=np.flatnonzero(x>0)
    if not len(nz): return 0.0
    size=x[nz[0]]; interval=float(nz[0]+1); prev=nz[0]
    for i in nz[1:]:
        size+=alpha*(x[i]-size)
        interval+=alpha*(i-prev-interval)
        prev=i
    return float((1-alpha/2)*size/interval)

def tsb(values, alpha=.1, beta=.1):
    if not 0<alpha<=1 or not 0<beta<=1: raise ValueError("Invalid smoothing")
    x=np.asarray(values,dtype=float)
    if not np.isfinite(x).all() or (x<0).any(): raise ValueError("Invalid demand")
    size=0.; probability=0.
    for value in x:
        probability+=beta*(float(value>0)-probability)
        if value>0:
            size=value if size==0 else size+alpha*(value-size)
    return float(size*probability)
