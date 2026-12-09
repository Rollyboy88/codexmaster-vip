"""Lua 5.3 standard <-> BGMI/tencent custom bytecode converter."""
import struct

KEY = bytes.fromhex("112136474657a78d9d8490d8ab008c35261af7e45805b8b31507d02c1e8ff6c8")
CUSTOM_TO_STD = {0:13,1:14,2:15,3:16,4:17,5:18,6:19,7:20,8:21,9:22,10:23,11:24,12:25,13:26,14:27,15:28,16:29,17:0,18:1,19:2,20:3,21:4,22:5,23:6,24:7,25:8,26:9,27:10,28:11,29:12,30:30,31:31,32:32,33:33,34:34,35:35,36:36,37:37,38:38,39:39,40:40,41:41,42:42,43:43,44:44,45:45,46:46}
STD_TO_CUSTOM = {v:k for k,v in CUSTOM_TO_STD.items()}
CUSTOM_HEADER = bytes.fromhex("1B4C7561530019930D0A1A0A04040408087856000000000000000000000028774001")
STD_HEADER = b"\x1bLuaS\x00\x19\x93\r\n\x1a\n\x04\x08\x04\x08\x08" + struct.pack("<q", 0x5678) + struct.pack("<d", 370.5) + b"\x01"

def xor(b, k=KEY):
    return bytes(x ^ k[i % len(k)] for i, x in enumerate(b))

class Reader:
    def __init__(self, d, pos=0, custom=False, size_t=8):
        self.d=d; self.p=pos; self.custom=custom; self.size_t=size_t
    def u8(self):
        v=self.d[self.p]; self.p+=1; return v
    def u32(self):
        v=struct.unpack_from("<I",self.d,self.p)[0]; self.p+=4; return v
    def i32(self):
        v=struct.unpack_from("<i",self.d,self.p)[0]; self.p+=4; return v
    def u64(self):
        v=struct.unpack_from("<Q",self.d,self.p)[0]; self.p+=8; return v
    def raw(self,n):
        v=bytes(self.d[self.p:self.p+n]); self.p+=n; return v
    def string(self):  # works for both formats
        n=self.u8()
        if n==0: return None
        if n==255:
            n = self.u64() if self.custom else (self.u32() if self.size_t==4 else self.u64())
        b=self.raw(n-1)
        return xor(b) if self.custom else b

class Writer:
    def __init__(self, custom=False):
        self.b=bytearray(); self.custom=custom
    def u8(self,v): self.b.append(v&255)
    def u32(self,v): self.b+=struct.pack("<I",v)
    def i32(self,v): self.b+=struct.pack("<i",v)
    def u64(self,v): self.b+=struct.pack("<Q",v)
    def raw(self,b): self.b+=b
    def string(self,b):
        if b is None: self.u8(0); return
        n=len(b)+1
        if n<255: self.u8(n)
        else: self.u8(255); (self.u64(n) if self.custom else self.u64(n))
        self.raw(xor(b) if self.custom else b)

# ---- parse ----
def _parse_proto(r, custom):
    p={}
    p["src"]=r.string()
    p["ld"]=r.i32(); p["ll"]=r.i32()
    p["np"]=r.u8(); p["va"]=r.u8(); p["ms"]=r.u8()
    n=r.i32()
    if n<0 or n>2_000_000: raise ValueError("bad code count %d @%d"%(n,r.p))
    p["ins"]=[r.u32() for _ in range(n)]
    if custom: p["ins"]=[(w & ~0x3f) | CUSTOM_TO_STD.get(w & 0x3f, w & 0x3f) for w in p["ins"]]
    n=r.i32()
    K=[]
    for _ in range(n):
        t=r.u8()
        if t==0: K.append((t,None))
        elif t==1: K.append((t,r.u8()))
        elif t in (3,19): K.append((t,r.raw(8)))
        elif t in (4,20): K.append((t,r.string()))
        else: raise ValueError("const tag %d @%d"%(t,r.p))
    p["K"]=K
    n=r.i32()
    if n<0 or n>1_000_000: raise ValueError("bad upval count %d @%d"%(n,r.p))
    p["upvals"]=r.raw(2*n)
    n=r.i32()
    if n<0 or n>1_000_000: raise ValueError("bad proto count %d @%d"%(n,r.p))
    p["subs"]=[_parse_proto(r,custom) for _ in range(n)]
    n=r.i32()
    if custom:
        raw=r.raw(n)  # delta bytes
        prev=p["ld"]; lines=[]
        for b in raw:
            d=b if b<=127 else b-256
            prev+=d; lines.append(prev)
        p["lineinfo"]=lines
        nab=r.i32(); r.raw(8*nab)  # absolute line info (unused)
    else:
        p["lineinfo"]=[r.i32() for _ in range(n)]
    n=r.i32()
    locs=[]
    for _ in range(n):
        s=r.string(); a=r.i32(); b=r.i32(); locs.append((s,a,b))
    p["locs"]=locs
    n=r.i32()
    p["upvs"]=[r.string() for _ in range(n)]
    return p

def parse_custom(data, pos=34):
    return _parse_proto(Reader(data,pos,custom=True), True)

def parse_std(data, pos=34):
    return _parse_proto(Reader(data,pos,custom=False,size_t=8), False)

def _write_proto(p,w,custom):
    w.string(p["src"]); w.i32(p["ld"]); w.i32(p["ll"])
    w.u8(p["np"]); w.u8(p["va"]); w.u8(p["ms"])
    w.i32(len(p["ins"]))
    if custom:
        for x in p["ins"]:
            op = x & 0x3f
            w.u32((x & ~0x3f) | STD_TO_CUSTOM.get(op, op))
    else:
        for x in p["ins"]: w.u32(x)
    w.i32(len(p["K"]))
    for t,v in p["K"]:
        w.u8(t)
        if t==0: pass
        elif t==1: w.u8(v)
        elif t in (3,19): w.raw(v)
        elif t in (4,20): w.string(v)
        else: raise ValueError(t)
    w.i32(len(p["upvals"])//2); w.raw(p["upvals"])
    w.i32(len(p["subs"]))
    for s in p["subs"]: _write_proto(s,w,custom)
    if custom:
        lines=p["lineinfo"]
        if lines:
            prev=p["ld"]; out=bytearray()
            for ln in lines:
                out.append((ln-prev)&0xFF); prev=ln
            w.i32(len(out)); w.raw(bytes(out))
        else:
            w.i32(0)
        w.i32(0)  # abs line info
    else:
        w.i32(len(p["lineinfo"]))
        for ln in p["lineinfo"]: w.i32(ln)
    w.i32(len(p["locs"]))
    for s,a,b in p["locs"]: w.string(s); w.i32(a); w.i32(b)
    w.i32(len(p["upvs"]))
    for s in p["upvs"]: w.string(s)

def to_custom(p):
    w=Writer(custom=True); w.raw(CUSTOM_HEADER); _write_proto(p,w,True)
    return bytes(w.b)

def to_std(p):
    w=Writer(custom=False); w.raw(STD_HEADER); _write_proto(p,w,False)
    return bytes(w.b)

def std_to_custom(std_bytes):
    return to_custom(parse_std(std_bytes))

def custom_to_std(custom_bytes):
    return to_std(parse_custom(custom_bytes))
