from measure import *
from coeff import RAW
def get_data(t):
 # extract 16x16 averages where smooth
 a=np.memmap('IMG/100S.raf',offset=3279872,dtype='<u2',mode='r',shape=(8754,11808))[8:8744,8:11656]
 b=load(t,False,'HBtest/v2render')
 yy,xx=np.mgrid[32:8704:24,32:11616:24];xx=xx.ravel();yy=yy.ravel()
 bx=np.rint((xx+.5)*b.shape[1]/11648-.5).astype(int);by=np.rint((yy+.5)*b.shape[0]/8736-.5).astype(int)
 def memb(a,yy,xx):
  return np.stack([a[yy+i,xx+j] for i in range(-6,6) for j in range(-6,6)],1)
 av=memb(a,yy,xx).reshape(-1,6,2,6,2).mean((1,3))
 x=(np.c_[av[:,0,0],.5*(av[:,0,1]+av[:,1,0]),av[:,1,1]]-256)/65279/RAW[t]['sn']
 bv=memb(b,by,bx)/65535
 y=bv.mean(1)
 good=(bv.std(1).max(1)<.022)&(x.min(1)>.0001)&(x.max(1)<1.15)
 # balance chroma and exposure, downweight near-neutral clutter
 xx=x[good];yy=y[good]
 bins=np.rint(np.c_[xx/xx.mean(1)[:,None]*16,np.log2(xx.mean(1))*4]).astype(int)
 _,i,n=np.unique(bins,axis=0,return_inverse=True,return_counts=True)
 w=1/(n[i.ravel()]+12)**.78
 return xx,yy,w/w.mean()
def knots(t):
 a=patches('IMG/100S.raf',SPECS['100S.raf'])/65279/RAW[t]['sn']
 y=sample(load(t,False,'HBtest/v2render'),SPECS['100S.raf'])
 return a,y
def fit(t):
 x,y,w=get_data(t);xa,ya=knots(t)
 print(t,len(x))
 x=np.r_[x,xa];y=np.r_[y,ya];w=np.r_[w,np.ones(24)*len(w)/80]
 levels=np.geomspace(.00001,2,180)
 # initialize from grey samples
 t0=np.interp(levels,np.r_[0,xa[:17:-1,1],.55,.85,2],np.r_[0,ya[:17:-1].mean(1),.976,1,1])
 t0=np.tile(t0[:,None],(1,3))
 X=x/(.003+x.mean(1,keepdims=True))
 for it in range(10):
  z=np.stack([np.interp(y[:,c],t0[:,c],levels) for c in range(3)],1)
  ww=w[:,None]*(y<.86)*(y>.055)
  if it: ww*=1/(1+(abs(y-pred)/.06)**2)
  Y=z/(.003+x.mean(1,keepdims=True))
  mat=np.stack([np.linalg.solve(X.T@(X*ww[:,c:c+1])+.001*np.eye(3),X.T@(Y[:,c]*ww[:,c])) for c in range(3)])
  mat/=mat.sum(1)[:,None]
  lin=x@mat.T
  def curve(c):
   p=lin[:,c];q=y[:,c];l=np.log(levels)
   idx=np.rint((np.log(np.maximum(p,levels[0]))-l[0])/(l[1]-l[0])).astype(int).clip(0,len(l)-1)
   nw=w*(p>0)/(1+(abs(q-np.interp(p,levels,t0[:,c]))/.07)**2)
   n=np.bincount(idx,weights=nw,minlength=len(l));s=np.bincount(idx,weights=nw*q,minlength=len(l))
   d=np.diff(np.eye(len(l)),n=2,axis=0)
   ref=t0[:,c].copy();ref[levels>.85]=1
   a=np.linalg.solve(np.diag(n+5)+d.T@d*12000,s+5*ref)
   return np.maximum.accumulate(np.clip(a,0,1))
  t0=np.stack([curve(c) for c in range(3)],1)
  pred=np.stack([np.interp(lin[:,c],levels,t0[:,c]) for c in range(3)],1)
 print(mat);errors(ya,pred[-24:]);print('scene pred',np.percentile(np.abs(y-pred),[50,90,99])*255)
 return x,y,w,levels,t0,mat,pred
if __name__=='__main__':
 for t in ('X1D','X2D2'):
  data=fit(t)
  np.savez('fit_'+t+'.npz',**dict(zip(('x','y','w','lv','curve','matrix','pred'),data)))
