"""GFX 100 / 100S -> derivative 3FR, experimental. Leaves inputs untouched."""
from pathlib import Path
from fractions import Fraction
import io, os, struct, sys, tempfile, uuid, zlib
import numpy as np
from PIL import Image
from headers import HEADERS
from coeff import RAW

MATRICES = {
    'X2D2': [[.52558761,.10068089,-.04409954],[-.10171626,1.07843329,-.04346079],[-.00176993,-.00789017,1.05739326]],
    'X1D': [[.489652224,.106763566,-.000395251],[-.080532632,.993609097,.066862396],[-.011239801,.012848513,1.12540895]]
}
# plane size, active origin, crop size, black, white, raw start
LAYOUT = {'X2D2': (8842,11904,96,128,8742,11656,4096,64763,28672),
          'X1D': (6304,8384,100,50,6200,8272,256,65535,4673536)}
STUDIO = np.array([.48213585,1.,.67629302])

def model(path):
    with open(path,'rb') as f: b=f.read(60)
    if len(b)!=60 or not b.startswith(b'FUJIFILMCCD-RAW '):
        raise ValueError('非富士 RAF')
    return b[28:60].split(b'\0')[0].replace(b' ',b'').upper()

def decode_compressed(path):
    try:
        import rawpy
    except ImportError:
        if sys.platform!='darwin':
            raise RuntimeError('压缩 RAF 需安装 rawpy')
        # LibRaw 0.21 C API. raw2image returns a sparse four-channel visible image.
        import ctypes as C
        lib=C.CDLL('/Applications/Siril.app/Contents/Frameworks/libraw.23.dylib')
        P,I,S=C.c_void_p,C.c_int,C.c_char_p
        def fn(n,r,*a):
            f=getattr(lib,'libraw_'+n);f.restype=r;f.argtypes=a
            return f
        if not fn('version',S)().startswith(b'0.21.'):
            raise ValueError('需要 rawpy 或 LibRaw 0.21')
        p=fn('init',P,I)(0)
        if not p: raise MemoryError()
        try:
            if fn('open_file',I,P,S)(p,os.fsencode(path)) or fn('unpack',I,P)(p) or fn('raw2image',I,P)(p):
                raise ValueError('LibRaw 无法解码该压缩 RAF')
            h,w=fn('get_iheight',I,P)(p),fn('get_iwidth',I,P)(p)
            if not (8736<=h<=8800 and 11648<=w<=11808): raise ValueError('未知 RAW 尺寸')
            pix=C.c_void_p.from_address(p)
            if not pix.value: raise ValueError('LibRaw 未返回图像')
            a=np.ctypeslib.as_array(C.cast(pix,C.POINTER(C.c_uint16)),shape=(h,w,4))
            out=np.empty((h,w),dtype=np.uint16)
            for j,k,index in [(0,0,0),(0,1,1),(1,0,3),(1,1,2)]:
                if fn('COLOR',I,P,I,I)(p,j,k)!=index: raise ValueError('未知 CFA')
                out[j::2,k::2]=a[j::2,k::2,index]
            return out
        finally: fn('close',None,P)(p)
    with rawpy.imread(str(path)) as r:
        if bytes(r.color_desc[i] for i in r.raw_pattern.ravel())!=b'RGGB':
            raise ValueError('未知 Bayer 排列')
        return r.raw_image_visible.copy()

def read_raf(path):
    path=Path(path)
    ident=model(path)
    if ident not in (b'GFX100',b'GFX100S'): raise ValueError('仅支持 GFX 100 / GFX 100S')
    with path.open('rb') as f:
        f.seek(84);j,n,_,_,base,size=struct.unpack('>6I',f.read(24))
        if not 0<n<=64000000 or base+size>path.stat().st_size:raise ValueError('RAF 长度异常或文件不完整')
        f.seek(j)
        with Image.open(io.BytesIO(f.read(n))) as im:
            ex=im.getexif(); meta=dict(ex.get_ifd(34665)); meta[274]=ex.get(274,1)
        f.seek(base); a=f.read(min(65536,size))
    if a[:4]!=b'II*\0': raise ValueError('未知 FujiIFD')
    def tags(pos):
        num=struct.unpack_from('<H',a,pos)[0]
        if num>256:raise ValueError('FujiIFD 标签数量异常')
        res={}
        for i in range(num):
            k=pos+2+12*i;t,typ,count,value=struct.unpack_from('<HHII',a,k)
            if typ in (4,13) and 0<count<=64:
                res[t]=struct.unpack_from('<%dI'%count,a,k+8 if count==1 else value)
        return res
    fields=tags(tags(struct.unpack_from('<I',a,4)[0])[0xf000][0])
    w,h,bits,off,length=[fields[0xf000+i][0] for i in (1,2,3,7,8)]
    if bits not in (14,16) or not(11648<=w<=12544 and 8736<=h<=8800) or off+length>size:
        raise ValueError('未识别的 RAF 尺寸、位深或长度')
    black=np.array(fields[0xf00a],dtype=np.float32)
    if len(black)!=4 or np.ptp(black)>0 or not 0<=black[0]<2**(bits-3):
        raise ValueError('黑电平未经验证')
    g,r,b=fields[0xf00e]
    if min(g,r,b)<=0: raise ValueError('缺少白平衡')
    neutral=np.array((g/r,1.,g/b))
    if length==w*h*2:
        a=np.memmap(path,mode='r',dtype='<u2',offset=base+off,shape=(h,w))
        # 11808 includes trailing padding. Full Bayer parity is RGGB.
        if (w,h)!=(11808,8754): a=decode_compressed(path)
        else:a=a[2:,0:11662]
    else:a=decode_compressed(path)
    h,w=a.shape
    if not(8736<=h<=8800 and 11648<=w<=11808) or int(a.max())>=2**bits:
        raise ValueError('解码尺寸或位深不符')
    return a,float(black[0]),2**bits-1,neutral,meta

def crop(a,hh,ww):
    h,w=a.shape
    y,x=2*round((h-hh)/4),2*round((w-ww)/4)
    if h<hh or w<ww:
        a=np.pad(a,((max(-y,0),max(0,y+hh-h)),(max(-x,0),max(0,x+ww-w))),mode='reflect')
        y,x=max(0,y),max(0,x)
    return a[y:y+hh,x:x+ww]

def downsample(a,h,w):
    # Separate Bayer phases; never use an RGB interpolator on the mosaic.
    dst=np.empty((h,w),dtype=np.uint16)
    for y,x in np.ndindex(2,2):
        p=Image.fromarray(a[y::2,x::2].astype(np.float32))
        vals=np.asarray(p.resize((w//2,h//2),Image.Resampling.LANCZOS))
        dst[y::2,x::2]=np.rint(vals.clip(0,65535)).astype(np.uint16)
    return dst

def transform(a,black,white,target):
    H,W,y,x,h,w,zero,top,_=LAYOUT[target]
    spec=RAW[target]
    m=np.asarray(spec['mat'],np.float32)
    sn=np.asarray(spec['sn'],np.float32)
    tn=np.asarray(spec['tn'],np.float32)
    scale=spec["gain"]/(white-black)
    if target=='X1D':
        a=downsample(crop(a,8736,11648),h,w)
    else:a=crop(a,h,w)
    dst=np.full((H,W),zero,dtype='<u2')
    clipped=0
    # Estimate other colours at each site. Only off-diagonal contributions use neighbours.
    # Reflect at frame borders. Process strips with two rows of context.
    for i in range(0,h,192):
        end=min(h,i+192)
        p=np.pad(a[max(0,i-2):end+2],((max(0,2-i),max(0,end+2-h)),(2,2)),mode='reflect').astype(np.float32)-black
        for j,k in np.ndindex(2,2):
            def v(d,e):
                return p[2+j+d:2+j+d+end-i:2,2+k+e:2+k+e+w:2]
            center=v(0,0)
            hor=(v(0,-1)+v(0,1))*.5
            ver=(v(-1,0)+v(1,0))*.5
            if j==k:
                dh=np.abs(v(0,-1)-v(0,1))+np.abs(v(0,-2)+v(0,2)-2*center)+4
                dv=np.abs(v(-1,0)-v(1,0))+np.abs(v(-2,0)+v(2,0)-2*center)+4
                green=(hor*dv+ver*dh)/(dh+dv)
                opp=(v(-1,-1)+v(1,-1)+v(-1,1)+v(1,1))*.25
                red,blue=(center,opp) if j==0 else (opp,center)
            else:
                green=center
                red,blue=(hor,ver) if j==0 else (ver,hor)
            u,vv,q,d,e,f=m[j+k]
            R,G,B=red/sn[0],green,blue/sn[2]
            R0,G0,B0=np.maximum(R,0),np.maximum(G,0),np.maximum(B,0)
            linear=R*u+G*vv+B*q
            poly=linear+d*np.sqrt(R0*G0)+e*np.sqrt(G0*B0)+f*np.sqrt(B0*R0)
            z=poly*(tn[j+k]*scale)
            # Soft compression above 72% of target range only.
            high=np.maximum(z-.72,0)
            z=z-high+high/(1+high/.28)
            val=np.rint(z*(top-zero)+zero)
            clipped+=int(np.count_nonzero((val<0)|(val>top)))
            dst[y+i+j:y+end:2,x+k:x+w:2]=val.clip(0,top).astype(np.uint16)
    # Extend the edges for interpolation outside the default crop, staying clear of masks.
    edge=np.pad(dst[y:y+h,x:x+w],((4,4),(2,2)),mode='reflect')
    dst[y-4:y+h+4,x-2:x+w+2]=edge
    return dst,clipped


def make_header(t,neutral,meta):
    b=bytearray(zlib.decompress(HEADERS[t]))
    two=t=='X2D2'
    def put(pos,n,s):
        b[pos:pos+n]=s.encode('ascii','replace')[:n-1].ljust(n,b'\0')
    def rat(pos,value,signed=False):
        q=Fraction(float(value)).limit_denominator(1000000)
        struct.pack_into('<ii' if signed else '<II',b,pos,q.numerator,q.denominator)
    def short(pos,value):
        struct.pack_into('<H',b,pos,min(max(0,int(value)),65535))
    date=str(meta.get(36867,'')).split('\0')[0]
    for pos in ((440,1476) if two else (399,1038)):put(pos,20,date)
    uid=uuid.uuid4().hex.upper().encode('ascii')
    p=920 if two else 593;b[p:p+16]=uid[-16:]
    p=1528 if two else 1066;b[p:p+32]=uid
    for i,v in enumerate(neutral):
        struct.pack_into('<II',b,(868 if two else 569)+i*8,65536,round(65536/v))
    short(126,meta.get(274,1))
    short(1272 if two else 942,meta.get(34855,0))
    short(1260 if two else 930,meta.get(34850,0))
    short(1344 if two else 978,meta.get(37383,0))
    rat(1460 if two else 1022,meta.get(33434,0))
    rat(1468 if two else 1030,meta.get(33437,0))
    rat(1520 if two else 1058,meta.get(37386,0))
    put(432 if two else 386,8 if two else 13,'GB100' if two else 'GFXBridge')
    if two:
        rat(1504,meta.get(37380,0),True);rat(1512,meta.get(37381,0))
        short(1356,meta.get(37385,0));short(1404,meta.get(41989,0))
        put(1496,7,str(meta.get(36881,'')))
        put(1562,11,'FUJIFILM')
        put(1574,8,'GFX')
        # Use spare space after the private IFD instead of claiming the template's lens.
        lens=str(meta.get(42036,'GFX lens')).split('\0')[0][:80] or 'GFX lens'
        put(28468,82,lens)
        struct.pack_into('<II',b,1436,len(lens)+1 if len(lens)>=4 else 5,28468)
    return b

def preview(raw,t,neutral,header):
    # Fast sRGB proof, independent of Phocus. This does not alter Bayer data.
    _,_,y,x,h,w,black,white,_=LAYOUT[t]
    two=t=='X2D2'
    pos=796 if two else 497
    cm=np.array([n/d for n,d in struct.iter_unpack('<ii',header[pos:pos+72])]).reshape(3,3)
    inv=np.linalg.inv(cm)
    br=np.array([[.8951,.2664,-.1614],[-.7502,1.7135,.0367],[.0389,-.0685,1.0296]])
    srgb=np.array([[3.24045,-1.53714,-.49853],[-.96927,1.87601,.04156],[.05564,-.20403,1.05723]])
    adapt=np.linalg.inv(br)@np.diag((br@[.95047,1,1.08883])/(br@inv@neutral))@br
    mat=(srgb@adapt@inv).astype(np.float32)
    dst=np.empty((h//2,w//2,3),np.uint8)
    a=raw[y:y+h,x:x+w]
    # One preview pixel per RGGB quad, gentle highlight shoulder.
    for i in range(0,h,256):
        p=(a[i:i+256].astype(np.float32)-black)/(white-black)
        r=p[::2,::2];g=(p[::2,1::2]+p[1::2,::2])*.5;b=p[1::2,1::2]
        for c,(u,v,q) in enumerate(mat):
            z=np.maximum(0,(r*u+g*v+b*q)*2.7)
            z=z/(1+z**3)**(1/3)
            dst[i//2:i//2+len(r),:,c]=np.rint(255*np.where(z<=.0031308,12.92*z,1.055*z**(1/2.4)-.055)).clip(0,255).astype(np.uint8)
    im=Image.fromarray(dst).resize((3888,2918) if two else (1440,1080),Image.Resampling.LANCZOS)
    if not two:return im.tobytes()
    stream=io.BytesIO();im.save(stream,'JPEG',quality=91,subsampling=1)
    return stream.getvalue()

def write_3fr(raw,target,neutral,meta,path):
    head=make_header(target,neutral,meta)
    prev=preview(raw,target,neutral,head)
    offset=LAYOUT[target][-1]
    with open(path,'wb') as out:
        if target=='X2D2':
            length=(len(prev)+4095)//4096*4096
            struct.pack_into('<I',head,162,length)
            out.write(head);raw.tofile(out)
            start=struct.unpack_from('<I',head,114)[0]
            out.write(b'\xff'*(start-out.tell()));out.write(prev);out.write(bytes(length-len(prev)))
        else:
            out.write(head);out.write(prev);out.write(bytes(256))
            if out.tell()!=offset:raise ValueError('X1D preview size mismatch')
            raw.tofile(out)
    # Verify every stored Bayer sample plus white balance and preview bounds.
    with open(path,'rb') as f:
        header=f.read(len(head))
        if header!=head:raise IOError('3FR 头回读失败')
        p=868 if target=='X2D2' else 569
        decoded=np.array([n/d for n,d in struct.iter_unpack('<II',header[p:p+24])])
        if not np.allclose(decoded,neutral,rtol=.0001):raise IOError('白平衡回读失败')
        f.seek(struct.unpack_from('<I',header,114)[0])
        if f.read(len(prev))!=prev:raise IOError('预览回读失败')
        f.seek(offset)
        for i in range(0,len(raw),256):
            rows=raw[i:i+256]
            if f.read(rows.nbytes)!=rows.tobytes():raise IOError('Bayer 回读失败')

def convert(source,folder,target='X2D2',studio=False):
    if target not in MATRICES:raise ValueError('未知目标机型')
    source=Path(source);folder=Path(folder)
    a,bl,wh,neutral,meta=read_raf(source)
    spec=RAW[target]
    base=np.asarray([.325770982,1,.70599388] if target=='X2D2' else [.34636281,1,.80690479])
    r,g,b=(STUDIO if studio else neutral)/np.asarray(spec["sn"])
    wb=np.asarray(spec["mat"])@np.array([r,g,b,np.sqrt(r*g),np.sqrt(g*b),np.sqrt(r*b)])
    wb=base*(wb/np.sum(spec["mat"],axis=1))
    wb=wb/wb[1]
    if not np.all(np.isfinite(wb)) or wb.min()<.025 or wb.max()>8:raise ValueError('白平衡超出范围')
    raw,clipped=transform(a,bl,wh,target)
    folder.mkdir(exist_ok=True,parents=True)
    stem=source.stem+'_'+target+'_V2'+('_Studio' if studio else '_AsShot')
    with tempfile.TemporaryDirectory(dir=str(folder)) as temp:
        tmp=Path(temp)/'stage.3FR'
        write_3fr(raw,target,wb,meta,tmp)
        for i in range(10000):
            out=folder/(stem+('_'+str(i) if i else '')+'.3FR')
            try:
                if os.name=='nt': os.rename(tmp,out)
                else:
                    try: os.link(tmp,out)
                    except FileExistsError: raise
                    except OSError:
                        import shutil
                        with out.open('xb') as dest:
                            try:
                                with tmp.open('rb') as inp:shutil.copyfileobj(inp,dest)
                            except BaseException:
                                out.unlink()
                                raise
                return out,clipped,target
            except FileExistsError: continue
    raise FileExistsError('同名输出过多')

"""Direct 16-bit Adobe RGB renderer calibrated against the GFX-derived Phocus tests."""
from profiles import LOOK, ICC

def demosaic(a,lo,hi,black):
    # RGGB, even strip limits. Reconstruct green along low-gradient directions;
    # interpolate red/blue differences to preserve common luminance detail.
    h,w=a.shape
    p=np.pad(a[max(lo-4,0):hi+4],((max(4-lo,0),max(0,hi+4-h)),(4,4)),mode='reflect').astype(np.float32)-black
    g=p.copy()
    for k in [0,1]:
        def pix(i,j):return p[2+k+i:hi-lo+6+k+i:2,2+k+j:w+6+k+j:2]
        center=pix(0,0)
        dh=2*center-pix(0,2)-pix(0,-2); dv=2*center-pix(2,0)-pix(-2,0)
        wh=np.abs(dv)+np.abs(pix(1,0)-pix(-1,0))+2
        wv=np.abs(dh)+np.abs(pix(0,1)-pix(0,-1))+2
        hor=.5*(pix(0,-1)+pix(0,1))+.25*dh
        ver=.5*(pix(-1,0)+pix(1,0))+.25*dv
        g[2+k:-2:2,2+k:-2:2]=(hor*wh+ver*wv)/(wh+wv)
    d=p-g
    def channel(k):
        c=g[4:-4,4:-4].copy()
        for j,i in np.ndindex(2,2):
            def s(y,x):return d[4+j+y:4+hi-lo+j+y:2,4+i+x:4+w+i+x:2]
            if i==j==k:v=s(0,0)
            elif i==j:v=.25*(s(-1,-1)+s(-1,1)+s(1,-1)+s(1,1))
            elif j==k:v=.5*(s(0,-1)+s(0,1))
            else:v=.5*(s(-1,0)+s(1,0))
            c[j::2,i::2]+=v
        return c
    return channel(0),g[4:-4,4:-4],channel(1)

def render_profile(name):
    spec=LOOK[name]
    cube=np.frombuffer(zlib.decompress(bytes.fromhex(spec['cube'])),dtype='<u2').reshape(-1,3).astype(np.float32)
    matrix=np.asarray(spec['matrix'],np.float32)
    levels=np.array(spec['levels'])
    curves=np.asarray(spec['curve'])
    knots=np.arange(131073)/65536
    table=np.stack([np.interp(knots,levels,curves[:,c],left=0)*24 for c in range(3)]).astype(np.float32)
    # Avoid false colour at black where training data are sparse.
    toe=196
    table[:,:toe]=table[:,toe:toe+1]*(np.arange(toe,dtype=np.float32)/toe)**.63
    def apply(r,g,b):
        rgb=[]
        for c,(u,v,w) in enumerate(matrix):
            val=np.rint((r*u+g*v+b*w)*65536).clip(0,131072).astype(np.int32)
            rgb.append(table[c,val])
        ix=[a.astype(np.int32).clip(0,23) for a in rgb]
        f=[a-i.astype(np.float32) for a,i in zip(rgb,ix)]
        anchor=(ix[0]*25+ix[1])*25+ix[2]
        # Trilinear interpolation of the learned residual cube.
        out=np.empty((*r.shape,3),dtype='<u2')
        for c in range(3):
            def edge(k):
                a=cube[anchor+k,c]
                return a+(cube[anchor+k+1,c]-a)*f[2]
            def face(k):
                z=edge(k)
                return z+(edge(k+25)-z)*f[1]
            u=face(0)
            out[:,:,c]=np.rint(u+(face(625)-u)*f[0]).clip(0,65535).astype(np.uint16)
        return out
    return apply

def tif_header(h,w,orientation,channel):
    b=bytearray(4096);entries=[];off=512
    def tag(k,t,num,value):
        nonlocal off
        if isinstance(value,int):value=struct.pack('<H' if t==3 else '<I',value)
        if len(value)>4:
            b[off:off+len(value)]=value;v=struct.pack('<I',off);off+=len(value)+(len(value)%2)
        else:v=value.ljust(4,b'\0')
        entries.append(struct.pack('<HHI',k,t,num)+v)
    tag(256,4,1,w);tag(257,4,1,h);tag(258,3,3,struct.pack('<3H',16,16,16))
    tag(259,3,1,1);tag(262,3,1,2)
    label=b'GFXColor | Direct approximation | '+channel.encode('ascii')+b'\0'
    tag(270,2,len(label),label)
    tag(273,4,1,4096);tag(274,3,1,int(orientation));tag(277,3,1,3);tag(278,4,1,h)
    tag(279,4,1,h*w*6);tag(282,5,1,struct.pack('<II',300,1));tag(283,5,1,struct.pack('<II',300,1))
    tag(284,3,1,1);tag(296,3,1,2);tag(34675,7,len(ICC),ICC)
    start=struct.pack('<2sHIH',b'II',42,8,len(entries))+b''.join(entries)+bytes(4)
    b[:len(start)]=start
    return b

def direct(source,folder,target='X2D2',studio=False,ev=0.0):
    source=Path(source);folder=Path(folder)
    a,bl,wh,neutral,meta=read_raf(source)
    h,w=8736,11648
    a=crop(a,h,w)
    gains=np.asarray(2.**ev/(wh-bl)/(STUDIO if studio else neutral),np.float32)
    look=render_profile(target)
    folder.mkdir(exist_ok=True,parents=True)
    stem=source.stem+'_'+target+'_Direct'+('_Studio' if studio else '_AsShot')
    for i in range(10000):
        out=folder/(stem+('_'+str(i) if i else '')+'.tif')
        try: f=out.open('xb+')
        except FileExistsError:continue
        try:
            with f:
                b=tif_header(h,w,meta.get(274,1),target)
                f.write(b)
                for y in range(0,h,128):
                    strip=demosaic(a,y,min(h,y+128),bl)
                    rgb=look(*[v*g for v,g in zip(strip,gains)])
                    rgb.tofile(f)
                if f.tell()!=4096+h*w*6:raise IOError('TIFF 文件长度不符')
                f.seek(0)
                if f.read(4096)!=b:raise IOError('TIFF 文件头不符')
                f.seek(-w*6,2)
                if f.read()!=rgb[-1].tobytes():raise IOError('TIFF 回读失败')
            return out,0,target+' Direct'
        except BaseException:
            out.unlink()
            raise
    raise FileExistsError('同名输出过多')


def main(args):
    import argparse
    ap=argparse.ArgumentParser(description=__doc__,epilog="FUJIRaw Bridge 原作者：HippsZ · https://www.rednote.com/user/profile/61bc9e3100000000210283c0")
    ap.add_argument('files',type=Path,nargs='+')
    ap.add_argument('--target',choices=['X2D2','X1D','both'],default='X2D2')
    ap.add_argument('--studio',action='store_true',help='Use the supplied test-scene neutral; otherwise retain source WB')
    ap.add_argument('-o','--output',type=Path)
    ap.add_argument('--format',choices=['raw','tiff','both'],default='raw')
    ap.add_argument('--ev',type=float,default=0,help='Exposure compensation in Direct TIFF mode only')
    opt=ap.parse_args(args);fail=0
    if not -5<=opt.ev<=5:ap.error('--ev must be within -5 to +5')
    for path in opt.files:
        for t in (['X2D2','X1D'] if opt.target=='both' else [opt.target]):
          for fmt in (['raw','tiff'] if opt.format=='both' else [opt.format]):
            print('正在处理',path.name,'→',t,fmt,flush=True)
            try:
                folder=opt.output or path.parent/'GFX-Color'
                out,n,_=direct(path,folder,t,opt.studio,opt.ev) if fmt=='tiff' else convert(path,folder,t,opt.studio)
                print('回读通过',out,('截断采样 '+str(n)) if fmt=='raw' else '16-bit Adobe RGB',flush=True)
            except Exception as exc:
                fail=1;print('失败',path,repr(exc),file=sys.stderr,flush=True)
    return fail
if __name__=='__main__':sys.exit(main(sys.argv[1:]))

