"""Numerical implementation of the existing offline Solo predictor (legacy controller).
Caller passes fit features and training labels only. Evaluation functions are stateless.
"""
from buyer_base import *
def init(dim,seed,dtype=np.float32):
 r=rng(seed,'initial');w=[]
 for v,h in [(dim,128),(128,64),(64,18)]:
  w.extend([r.normal(0,(2/v)**.5 if v!=64 else .04,(v,h)).astype(dtype),np.zeros(h,dtype)])
 return w
def fw(x,w):
 a,b,c,d,e,f=w
 h=np.maximum(x@a+b,0);t=np.maximum(h@c+d,0)
 return h,t,t@e+f
def predict(x,w):return fw(x,w)[2]
