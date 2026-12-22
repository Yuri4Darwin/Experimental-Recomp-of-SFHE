"""Decode the supplied DragonBones SWF atlas first frame (twips)."""
import struct,zlib
from collections import defaultdict

class Bits:
    def __init__(self,data):
        self.data=data
        self.i=0
    def read(self,n,signed=False):
        if not n:return 0
        start=self.i
        self.i+=n
        if self.i>8*len(self.data):raise ValueError("truncated shape")
        v=int.from_bytes(self.data[start//8:(self.i+7)//8],"big")>>(-self.i%8)&((1<<n)-1)
        return v-(1<<n) if signed and v>>(n-1) else v
    def take(self,n):
        start=(self.i+7)//8
        self.i=(start+n)*8
        if start+n>len(self.data):raise ValueError("truncated record")
        return self.data[start:start+n]
    def byte(self):return self.take(1)[0]
    def word(self):return int.from_bytes(self.take(2),'little')
    def pair(self,n):return self.read(n,True),self.read(n,True)
    def rect(self):
        self.take(0)
        n=self.read(5)
        return self.pair(n),self.pair(n)
    def matrix(self):
        self.take(0)
        a,d=self.pair(self.read(5)) if self.read(1) else (65536,65536)
        b,c=self.pair(self.read(5)) if self.read(1) else (0,0)
        return (a/65536,b/65536,c/65536,d/65536,*self.pair(self.read(5)))

def tags(bits):
    while True:
        h=bits.word()
        if not h:return
        size=h&63
        if size==63:size=int.from_bytes(bits.take(4),"little")
        yield h>>6,Bits(bits.take(size))

def frame(bits):
    for k,b in tags(bits):
        if k==1:return
        if k!=26 or b.byte()!=6:raise ValueError(("placement",k))
        yield b.word(),b.word(),b.matrix()

def decode(raw):
    if raw[:3]==b'CWS':raw=b'FWS'+raw[3:8]+zlib.decompress(raw[8:])
    if raw[:3]!=b'FWS' or len(raw)!=int.from_bytes(raw[4:8],"little"):raise ValueError("SWF header")
    b=Bits(raw[8:]);b.rect();b.take(4)
    sprites={};shapes={}
    for k,v in tags(b):
        if k==39:
            key=v.word();v.word();sprites[key]=list(frame(v))
        elif k in (2,22,83):
            key=v.word();shapes[key]=shape(k,v)
        elif k==26:
            if v.byte()!=6:raise ValueError("root placement")
            v.word();root=v.word()
    return root,sprites,shapes

def shape(kind,b):
    b.rect()
    if kind==83:b.rect();b.byte()
    def color():return tuple(b.take(4)) if kind==83 else (*b.take(3),255)
    def fill():
        k=b.byte()
        if not k:return color()
        if k in (16,18):
            matrix=b.matrix()
            return (k,matrix,[(b.byte(),color()) for _ in range(b.byte()&15)])
        raise ValueError(("fill",k))
    def count():
        n=b.byte()
        return b.word() if n==255 and kind!=2 else n
    fills=[];lines=[]
    def styles():
        fills.extend(fill() for _ in range(count()))
        for _ in range(count()):
            w=b.word()
            if kind==83:
                flags=int.from_bytes(b.take(2),"big")
                if flags&0x800 or (flags>>12)&3==2:raise ValueError(("line",flags))
            lines.append((w,color()))
        return b.read(4),b.read(4)
    nf,nl=styles()
    x=y=left=right=line=fo=lo=0
    paths=defaultdict(list)
    while True:
        if not b.read(1):
            flags=b.read(5)
            if not flags:break
            if flags&1:x,y=b.pair(b.read(5))
            if flags&2:left=(i:=b.read(nf)) and i+fo
            if flags&4:right=(i:=b.read(nf)) and i+fo
            if flags&8:line=(i:=b.read(nl)) and i+lo
            if flags&16:
                fo,lo=len(fills),len(lines)
                nf,nl=styles()
            continue
        straight=b.read(1);n=b.read(4)+2
        start=(x,y);ctrl=None
        if straight:
            if b.read(1):dx,dy=b.pair(n)
            elif b.read(1):dx,dy=0,b.read(n,True)
            else:dx,dy=b.read(n,True),0
        else:
            dx,dy=b.pair(n);x+=dx;y+=dy;ctrl=(x,y)
            dx,dy=b.pair(n)
        x+=dx;y+=dy
        if right:paths[right].append((start,ctrl,(x,y)))
        if left:paths[left].append(((x,y),ctrl,start))
        if line:paths[-line].append((start,ctrl,(x,y)))
    return fills,lines,paths

def atlas(raw,width,height):
    import ctypes as C
    root,sprites,shapes=decode(raw)
    if len(sprites[root])!=628 or (width,height)!=(1024,512):raise ValueError("unexpected atlas")
    cg=C.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics')
    P,D,N=C.c_void_p,C.c_double,C.c_size_t
    class Matrix(C.Structure):
        _fields_=[(s,D) for s in 'abcdef']
    def bind(name,result,*args):
        f=getattr(cg,'CG'+name);f.argtypes=args;f.restype=result
        return f
    pixels=bytearray(width*height*4)
    buf=(C.c_ubyte*len(pixels)).from_buffer(pixels)
    colors=bind('ColorSpaceCreateDeviceRGB',P)()
    ctx=bind('BitmapContextCreate',P,P,N,N,N,N,P,C.c_uint)(buf,width,height,8,width*4,colors,1)
    bind('ColorSpaceRelease',None,P)(colors)
    if not ctx:raise RuntimeError('bitmap context')
    def op(name,*args):return bind('Context'+name,None,P,*args)
    move=op('MoveToPoint',D,D);segment=op('AddLineToPoint',D,D)
    curve=op('AddQuadCurveToPoint',D,D,D,D)
    save=op('SaveGState');restore=op('RestoreGState');concat=op('ConcatCTM',Matrix)
    fill=op('EOFillPath');stroke=op('StrokePath');weight=op('SetLineWidth',D)
    paint=op('SetRGBFillColor',D,D,D,D);ink=op('SetRGBStrokeColor',D,D,D,D)
    def draw(key,depth=0):
        if depth>16:raise ValueError("nested sprite")
        if key in sprites:
            for _,child,m in sorted(sprites[key]):
                save(ctx);concat(ctx,Matrix(*m));draw(child,depth+1);restore(ctx)
            return
        fills,lines,paths=shapes[key]
        for style in sorted(paths,key=lambda i:(i<0,abs(i))):
            edges=defaultdict(list)
            for start,control,end in paths[style]:edges[start].append((control,end))
            while edges:
                start=pos=next(iter(edges));move(ctx,*pos)
                while pos in edges:
                    control,end=edges[pos].pop()
                    if not edges[pos]:del edges[pos]
                    if control:curve(ctx,*control,*end)
                    else:segment(ctx,*end)
                    pos=end
                    if pos==start:break
            if style>0:
                paint(ctx,*(x/255 for x in fills[style-1]));fill(ctx)
            else:
                w,c=lines[-style-1]
                weight(ctx,w or 20);ink(ctx,*(x/255 for x in c));stroke(ctx)
    try:
        concat(ctx,Matrix(.05,0,0,-.05,0,height))
        op("SetLineCap",C.c_int)(ctx,1);op("SetLineJoin",C.c_int)(ctx,1)
        draw(root)
    finally:op("Release")(ctx)
    for i,a in enumerate(pixels[3::4]):
        if 0<a<255:
            for j in range(4*i,4*i+3):pixels[j]=min(255,(pixels[j]*255+a//2)//a)
    return bytes(pixels)

def load_soldier(a):
    info,data=a.pending_swf[0]
    factory,mid=a.closures[a.image_info[info]['complete']]
    if mid!=893 or a.obj[factory][0]!='StarlingFactory':raise ValueError('SWF destination')
    name='unit_newanis'
    xml,=[p for p,n in a.xmlnodes.items() if n.tag=='TextureAtlas' and n.get("name")==name]
    root=a.xmlnodes[xml]
    w,h=int(root.get('width')),int(root.get('height'))
    from capture import png
    a.images[name]=(w,h,png(w,h,atlas(a.bytearrays[data],w,h)))
    bitmap=a._display('flash.display.BitmapData')
    a.bitmapdata[bitmap]=name
    texture=a.call(1173,a.globals['Texture'][1],bitmap,0,0,1.)
    obj=a.new('StarlingTextureAtlas')
    a.call(1376,obj,texture,xml,0)
    a.call(887,factory,obj|1,a.intern(name))
    a.pending_swf.pop(0)
    return obj
