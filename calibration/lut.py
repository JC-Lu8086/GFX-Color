from train import *
import zlib
def compute(t):
 a=np.load('fit_'+t+'.npz')
 x,y,w,lv,curve,mat,pred=[a[k] for k in ('x','y','w','lv','curve','matrix','pred')]
 assert all(np.isfinite(p).all() for p in (x,y,w,lv,curve,mat,pred))
 # radial basis functions in gamma-coded RGB, bounded correction outside sample hues
 axis=np.linspace(0,1,6)
 anchors=np.stack(np.meshgrid(axis,axis,axis),axis=-1).reshape(-1,3)
 def feat(z):
  d=(z*z).sum(1,keepdims=True)+(anchors*anchors).sum(1)-2*z@anchors.T
  return np.exp(-d/(2*.146**2))
 b=0;g=0
 for i in range(0,len(w),5000):
  sl=slice(i,i+5000)
  f=feat(pred[sl]);ww=w[sl]*np.minimum(1,.05/(np.linalg.norm(y[sl]-pred[sl],axis=1)+1e-6))
  g+=(f.T*ww)@f;b+=(f.T*ww)@(y[sl]-pred[sl])
 reg=np.linalg.solve(g+np.eye(len(g))*4,b)
 corr=lambda zz:zz+np.clip(feat(zz)@reg,-.065,.065)*np.minimum(zz*20,1)*np.minimum((1-zz)*12,1)
 errors(y[-24:],corr(pred[-24:]))
 # 25^3 adjustment cube; interpolate after per-channel tone mapping
 grid=np.linspace(0,1,25)
 rgb=np.stack(np.meshgrid(grid,grid,grid,indexing='ij'),axis=-1).reshape(-1,3)
 table=corr(rgb).clip(0,1)
 assert np.isfinite(table).all()
 return dict(levels=lv.tolist(),curve=curve.tolist(),matrix=mat.tolist(),cube=zlib.compress(np.rint(table*65535).astype('<u2').tobytes(),9).hex())
if __name__=='__main__':
 with open('profiles.py','w') as f:
  f.write('LOOK = '+repr({t:compute(t) for t in ['X1D','X2D2']})+'\n')
  with open('HBtest/rendered/X1D_0003.tif','rb') as a:
   a.seek(4104);icc=a.read(560);assert icc[36:40]==b'acsp'
  f.write('ICC = bytes.fromhex("'+icc.hex()+'")\n')
