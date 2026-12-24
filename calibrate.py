"""Reproduce matrices using the four specified studio scene files. No preview pixel data."""
import numpy as np
from pathlib import Path
import sys
SPECS={
 '100S.raf': (3279872,8754,11808,8,8,8736,11648,256,847,236,71.3,70.3),
 '50S.raf': (3074560,6210,9216,8,12,6192,8256,65,844,233,71.3,70.3),
 'X2D2.3fr': (28672,8842,11904,96,128,8742,11656,4096,841,237,71.4,70.4),
 'X1D.3fr': (4673536,6304,8384,100,50,6200,8272,256,849,241,70.5,69.8)}
def patches(path,spec):
 o,h,w,y,x,hh,ww,b,x0,y0,dx,dy=spec
 a=np.memmap(path,mode='r',dtype='<u2',offset=o,shape=(h,w))[y:y+hh,x:x+ww]
 vals=[]
 for i in range(24):
  r=round((y0+i//6*dy)*hh/3072)*2
  c=round((x0+i%6*dx)*ww/4096)*2
  v=a[r-60:r+60,c-60:c+60]
  p,q,s,t=np.median(v.reshape(60,2,60,2),axis=(0,2)).flatten()-b
  vals.append([p,(q+s)/2,t])
 return np.array(vals)
def chrom(x):return x/x.sum(1,keepdims=True)
def norm(x):return x/x[:,1:2]
def fit(x,y):
 # homogeneous, grey-preserving, with weak prior towards identity
 u=x.sum(1,keepdims=True)
 v=x/u;w=y/u
 d=np.array([[1.,0],[0,1],[-1,-1]])
 z=v@d
 return np.eye(3)+(d@np.linalg.solve(z.T@z+.008*np.eye(2),z.T@(w-v))).T
def err(x,y):return np.linalg.norm(chrom(x)-chrom(y),axis=1).mean()*100
def compare(a,b):
 sa=np.mean(norm(a[19:22]),axis=0);sb=np.mean(norm(b[19:22]),axis=0)
 x=a/sa;y=b/sb
 y=y/np.median(y[18:22,1]/x[18:22,1])
 m=fit(x[:18],y[:18])
 ma=m/sa*sb[:,None]
 p=np.stack([fit(np.delete(x[:18],i,0),np.delete(y[:18],i,0))@x[i] for i in range(18)])
 print('neutral',sa,sb,'\nWB domain',m,'\nraw',ma,'\nneutral-scaled, fit, leave-one-out, direct',err(x[:18],y[:18]),err(x[:18]@m.T,y[:18]),err(p,y[:18]),err(a[:18],b[:18]))
 print('raw chroma errors',err(a[:18]/sa*sb,b[:18]),err(a[:18]@ma.T,b[:18]),err(p*sb,b[:18]))
 return ma
if __name__=='__main__':
 root=Path(sys.argv[1]);a,f,b,c=[patches(root/k,v) for k,v in SPECS.items()]
 print(a.astype(int));print(b.astype(int));print(c.astype(int))
 for i,j in [(a,b),(a,c),(f,c)]:compare(i,j)
