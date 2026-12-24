"""Build a modified copy for the exact supplied V2 archive. Never executes the original."""
from pathlib import Path
import struct, hashlib, zlib, marshal, sys
ROOT=Path(__file__).resolve().parent
EXPECTED='d03dbfc9cd2cff1a099e1c92537ec5c4dbfc8550eb6db5487625a5fe0f7cd8e0'
MAGIC=b'MEI\014\013\012\013\016'
def archive(blob):
    ix=blob.rfind(MAGIC)
    if ix<0 or ix+88!=len(blob):raise ValueError('Unexpected footer')
    _,size,start,n,ver,dll=struct.unpack_from('>8sIIII64s',blob,ix)
    a=len(blob)-size
    assert ver==310 and a>0 and start+n==size-88
    toc=bytearray(blob[a+start:ix]);entries=[];k=0
    while k<len(toc):
        length,pos,sz,us,flag,kind=struct.unpack_from('>IIIIbc',toc,k)
        assert 18<length<=len(toc)-k and pos+sz<=start
        name=toc[k+18:k+length].rstrip(b'\0').decode()
        entries.append((name,k,pos,sz,us,flag,kind))
        k+=length
    return blob[:a],blob[a:a+start],toc,entries
def launch_code(old):
    # 3.9 and 3.10 share marshal's code-object field layout and this straight-line sequence.
    if sys.version_info[:2] not in [(3,9),(3,10)]:
        raise RuntimeError('Build with CPython 3.9 or 3.10')
    core=(ROOT/'bridge.py').read_text(encoding='utf-8').replace('from headers import HEADERS',(ROOT/'headers.py').read_text(encoding='utf-8'))
    for module,key in [('profiles','LOOK, ICC'),('coeff','RAW')]:
        core=core.replace('from '+module+' import '+key,(ROOT/(module+'.py')).read_text(encoding='utf-8'))
    startup=(ROOT/'windows_ui.py').read_text(encoding='utf-8')
    text=("import marshal\nappenv={'__name__':'original_bridge','__file__':__file__}\n"
          "exec(marshal.loads("+repr(old)+"),appenv)\n"
          "addon={'__name__':'gfx100_extension'}\nexec("+repr(core)+",addon)\n"+startup)
    compile(text,'GFX100_Startup.py','exec')
    code=compile("exec('placeholder')",'fujiraw.py','exec')
    assert code.co_code==bytes([101,0,100,0,131,1,1,0,100,1,83,0])
    return marshal.dumps(code.replace(co_consts=(text,None)))
def patch(src,dst):
    data=Path(src).read_bytes()
    if hashlib.sha256(data).hexdigest()!=EXPECTED: raise ValueError('Not the selected V2 build')
    prefix,payload,toc,entries=archive(data)
    j=next(e for e in entries if e[0]=='fujiraw')
    _,k,pos,n,u,flag,kind=j
    assert flag==1 and kind==b's'
    old=zlib.decompress(payload[pos:pos+n])
    replacement=launch_code(old)
    packed=zlib.compress(replacement,9)
    diff=len(packed)-n
    struct.pack_into('>II',toc,k+8,len(packed),len(replacement))
    for name,idx,offset,*rest in entries:
        if offset>=pos+n:struct.pack_into('>I',toc,idx+4,offset+diff)
    new=payload[:pos]+packed+payload[pos+n:]
    footer=bytearray(data[-88:])
    struct.pack_into('>II',footer,8,len(new)+len(toc)+88,len(new))
    rebuilt=prefix+new+toc+footer
    pre,block,table,items=archive(rebuilt)
    assert pre==prefix and len(items)==len(entries)
    for a,b in zip(entries,items):
        assert a[:2]==b[:2] and a[5:]==b[5:]
        content=block[b[2]:b[2]+b[3]]
        if a==j:
            assert zlib.decompress(content)==replacement
        else:assert content==payload[a[2]:a[2]+a[3]]
    with Path(dst).open('xb') as f:f.write(rebuilt)
    print('Archive validated:',len(items),'members. Changed entry: fujiraw')
    print(hashlib.sha256(rebuilt).hexdigest(),dst)
if __name__=='__main__':patch(sys.argv[1],sys.argv[2])

