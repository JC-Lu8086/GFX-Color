from pathlib import Path
from calibrate import *
def load(t,orig=True,root='HBtest/rendered'):
 spec=SPECS[t+'.3fr']
 h,w=spec[5:7]
 files=list(Path(root).glob(('X' if orig else '100S_X')+t[1]+'*.tif'))
 path=sorted(files)[0]
 assert path.stat().st_size>=4664+w*h*6
 a=np.memmap(path,dtype='>u2',mode='r',offset=4664,shape=(h,w,3))
 return a
def sample(a,sp):
 h,w=a.shape[:2];x,y,dx,dy=sp[-4:]
 vals=[]
 for i in range(24):
  r=round((y+i//6*dy)*h/1536)
  c=round((x+i%6*dx)*w/2048)
  vals.append(np.median(a[r-50:r+50,c-50:c+50,:],axis=(0,1)))
 return np.array(vals)/65535
def lab(x):
 xyz=np.clip(x,0,1)**(563/256)@np.array([[.5767309,.2973769,.0270343],[.185554,.6273491,.0706872],[.1881852,.0752741,.9911085]])
 v=xyz/[.95047,1.,1.08883]
 x,y,z=np.where(v>.008856,np.cbrt(v),v*7.787+16/116).T
 return np.stack([116*y-16,500*(x-y),200*(y-z)],1)
def errors(a,b):
 d=np.linalg.norm(lab(a)-lab(b),axis=1);print('DE76 colors/greys/total',d[:18].mean(),d[18:].mean(),d.mean(),np.round(d,1))
if __name__=='__main__':
 for t in ['X2D2','X1D']:
  a=sample(load(t),SPECS[t+'.3fr']);b=sample(load(t,False),SPECS['100S.raf'])
  print(t,np.rint(np.c_[a,b]*255).astype(int));errors(a,b)
  aa=patches('IMG/100S.raf',SPECS['100S.raf'])/65279
  bb=patches('IMG/'+t+'.3fr',SPECS[t+'.3fr'])/(60667 if t=='X2D2' else 65279)
  print('neutral ratios',np.median(bb[19:22]/aa[19:22],axis=0))
