from measure import *
import json
def design(x):
 r,g,b=x.T
 return np.c_[x,np.sqrt(r*g),np.sqrt(g*b),np.sqrt(r*b)]
def fitter(x,y,p):
 xx=design(x);yy=y
 w=1/(np.mean(x,axis=1,keepdims=True)+.004)
 xw=xx*w;yw=yy*w
 prior=np.r_[np.eye(3),np.zeros((3,3))]
 return np.linalg.solve(xw.T@xw+np.eye(6)*p,xw.T@yw+prior*p)
def rawfit(t):
 a=patches('IMG/100S.raf',SPECS['100S.raf'])/65279
 b=patches('IMG/'+t+'.3fr',SPECS[t+'.3fr'])/(60667 if t=='X2D2' else 65279)
 sn=np.mean(norm(a[19:22]),0);tn=np.mean(norm(b[19:22]),0)
 x=a/sn;y=b/tn;gain=np.median(y[19:22,1]/x[19:22,1])
 y/=gain
 for p in [.002,.01,.025,.05,.1,.2]:
  loo=np.stack([design(x)[i]@fitter(np.delete(x,i,0),np.delete(y,i,0),p) for i in range(18)])
  m=fitter(x,y,p)
  print(t,p,np.mean(abs(loo-y[:18])/(y[:18]+.005)),err(loo*tn,y[:18]*tn),err((design(x)@m*tn)[:18],y[:18]*tn))
 print('gain',gain,'matrix',fitter(x,y,.01))
 return dict(gain=float(gain),sn=sn.tolist(),tn=tn.tolist(),mat=fitter(x,y,.01).T.tolist())
if __name__=='__main__':
 data={t:rawfit(t) for t in ['X1D','X2D2']}
 open('coeff.py','w').write('RAW = '+repr(data)+'\n')
