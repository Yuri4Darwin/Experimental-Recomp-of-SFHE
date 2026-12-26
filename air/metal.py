"""Offscreen Metal subset of Context3D for the extracted AOT image."""
import ctypes as C
from pathlib import Path
import struct
from host import Air,Stop,ix
from run import boot,resize

lib=C.CDLL(str(Path(__file__).with_name('air_metal.dylib')))
P=C.c_void_p
U=C.c_uint
lib.air_draw.argtypes=[P,P,C.c_char_p,U,C.c_char_p,U,C.c_char_p,U]
lib.air_render.argtypes=[P,C.c_double]
lib.air_open.restype=P
lib.air_display_device.argtypes=[P]
lib.air_display_device.restype=P
lib.air_present.argtypes=[P,P]
lib.air_close.argtypes=[P]
lib.air_close.restype=None
lib.air_configure.argtypes=[P,U,U,C.c_int]
lib.air_clear.argtypes=[P]+[C.c_double]*5+[U,U]
lib.air_read.argtypes=[P,P,C.c_size_t]

lib.air_texture.argtypes=[P,U,U]
lib.air_texture.restype=P
lib.air_upload.argtypes=[P,P,C.c_char_p,C.c_size_t,U,U,U]
lib.air_upload.restype=C.c_int

from draw_air import DrawState
class Metal(DrawState):
    def __init__(self):
        self.ptr=lib.air_open()
        if not self.ptr:raise Stop('Dispositivo Metal non disponibile')
        self.textures={}
        self.uploads=[]
        self.configs=[]
        self.check_errors=False
        self.completed=[]
    def release_texture(self,obj):
        handle=self.textures.pop(obj,None)
        if handle:lib.air_close(handle)
    def close(self):
        for handle in self.textures.values():lib.air_close(handle)
        self.textures.clear()
        if self.ptr:lib.air_close(self.ptr)
        self.ptr=None
    def configure(self,w,h,aa,depth,best):
        if not (1<=w<=2048 and 1<=h<=2048 and aa==0 and depth in (0,1) and not best):return False
        if not lib.air_configure(self.ptr,w,h,depth):return False
        self.configs.append((w,h,aa,depth,best))
        return True
    def render(self,fraction=1.):
        if not lib.air_render(self.ptr,fraction):raise Stop("Metal command buffer failed")
    def readback(self):
        w,h=self.configs[-1][:2]
        data=getattr(self,'read_buffer',None)
        if data is None or len(data)!=w*h*4:
            data=self.read_buffer=C.create_string_buffer(w*h*4)
        if not lib.air_read(self.ptr,data,len(data)):raise Stop('Lettura Metal fallita')
        return data
    def pixels(self):
        return self.readback().raw
    def upload(self,a,obj,data,level):
        if obj not in self.textures or level>11:return False
        if level:
            surface=a.scratch_bitmaps.get(data,{})
            if 'source' not in surface:return False
            key=surface['source']
            if surface['region']!=tuple(max(1,v>>level) for v in a.images[key][:2]):return False
        else:
            if data not in a.bitmapdata:return False
            key=a.bitmapdata[data]
        w,h,src=a.images[key]
        if not lib.air_upload(self.ptr,self.textures[obj],src,len(src),level,w,h):return False
        self.uploads.append((key.split('$')[0],max(1,w>>level),max(1,h>>level),level))
        return True
    def draw(self,a,index,first,count):
        if self.blend not in (('one','oneMinusSourceAlpha'),('one','zero')) or self.projection is None:return False
        vertex,fragment=a.programs[self.active_program]
        ops=(tuple(vertex[7::24]),tuple(fragment[7::24]))
        mode={((24,3),(0,)):0,((24,0),(40,)):1,((24,3,0),(40,3)):2}.get(ops)
        if mode is None:return False
        handle=self.textures.get(self.sampler)
        if mode and not handle:return False
        buf,offset,fmt=self.attributes[0]
        if (offset,fmt)!=(0,'float2'):return False
        if mode!=1 and self.attributes.get(1)!=(buf,2,'float4'):return False
        if mode and self.attributes.get(2)!=(buf,6,'float2'):return False
        _,stride,vert,vb=a.buffers[buf]
        _,_,invalid,ib=a.buffers[index]
        if not vert or invalid or stride!=8 or not vb or not ib:return False
        if count==0xffffffff:count=(len(ib)//2-first)//3
        indices=ib[first*2:first*2+count*6]
        if len(indices)!=count*6:return False
        params=struct.pack('<20fIB11x',*self.projection,*self.alpha,mode,self.blend==('one','zero'))
        opts=int.from_bytes(fragment[27:31],'little') if mode else 0
        return bool(lib.air_draw(self.ptr,handle,vb,len(vb),indices,len(indices)//2,params,opts))
    def invoke(self,a,name,kind,r):
        if self.bind(a,name,r):return True
        if name=="setProgram" and a.programs.get(r[1]):
            self.active_program=r[1];r[0]=4;return True
        if name=="setBlendFactors":
            self.blend=(a.string(r[1]),a.string(r[2]));r[0]=4;return True
        if name=="present":
            self.presentations=getattr(self,"presentations",0)+1;r[0]=4;return True
        if name=="setRenderToBackBuffer":
            self.target=None;r[0]=4;return True
        if name=="setScissorRectangle" and not r[1]:
            self.scissor=None;r[0]=4;return True
        if name=="setDepthTest" and not r[1] and a.string(r[2])=="always":
            self.depth_test=(False,"always");r[0]=4;return True
        if name=="setCulling" and a.string(r[1])=="none":
            self.culling="none";r[0]=4;return True
        if name=='createTexture' and kind==1:
            if a.string(r[3])!='bgra' or any(struct.unpack_from('<2I',a.m,r[13])):return False
            if len(self.textures)>=32:return False
            obj=a._display('flash.display3D.textures.Texture')
            handle=lib.air_texture(self.ptr,r[1],r[2])
            if not handle:return False
            self.textures[obj]=handle
            r[0]=obj
            return True
        if name=='driverInfo' and kind==2:
            r[0]=a.intern('Metal (offscreen)')
            return True
        if name=='enableErrorChecking':
            if kind==2:r[0]=int(self.check_errors);return True
            if kind!=3:return False
            self.check_errors=bool(r[1])
        elif name=='configureBackBuffer':
            if not self.configure(r[1],r[2],r[3],*struct.unpack_from('<2I',a.m,r[13])):return False
        elif name=='clear':
            args=struct.pack('<3I',*r[1:4])+a.m[r[13]:r[13]+36]
            *values,mask=struct.unpack('<5d2I',args)
            if not lib.air_clear(self.ptr,*values,mask&7):return False
        else:return False
        r[0]=4
        return True
    def connect(self,a):
        self.reset_draw()
        if a.context or a.context_requests!=[(a.stage3d,'auto','baselineConstrained')]:
            raise Stop('Richiesta Stage3D inattesa')
        a.gpu=self
        a.context=a._display('flash.display3D.Context3D')
        a.context_requests.pop()
        event=a._display('flash.events.Event')
        a.context_event=event
        for receiver,j in tuple(a.listeners[a.stage3d,'context3DCreate']):
            a.call(j,receiver,event|1 if ix.signatures[j][1]==['Object'] else event)
            self.completed.append(ix.labels[j])

def test_surface(g):
    if not g.configure(32,32,0,1,0):raise Stop('Configurazione di prova fallita')
    if not lib.air_clear(g.ptr,1,0,1,1,1,0,7):raise Stop('Clear fallito')
    if g.pixels()!=bytes([255,0,255,255])*1024:raise Stop('Pixel errati')
    if not lib.air_clear(g.ptr,0,0,0,0,0,1,6) or g.pixels()!=bytes([255,0,255,255])*1024:
        raise Stop('Maschera depth/stencil errata')
    if g.configure(0,32,0,1,0):raise Stop('Dimensione nulla accettata')
    g.configs.clear()
    print('OK Metal, 1024 pixel RGBA, depth e stencil con colore preservato')

def verify_loading(a,root,g):
    def require(ok,label):
        if not ok:raise AssertionError(label)
    require(g.configs==[(32,32,0,0,0),(1024,768,0,0,0)],'buffer')
    require(g.uploads==[('loading_png',1024>>i,1024>>i,i) for i in range(11)],'mipmap')
    star=a.get(root,'starMain')
    main=a.get(root,'main')
    require(main and main==a.get(star,'mRoot') and a.get(star,'mContext')==a.context,'Main')
    require(a.get(main,'mParent')==a.get(star,'mStage'),'Main parent')
    atlas=next(p for p,(name,_) in a.obj.items() if name=='TextureAtlas')
    xml=next(node for node in a.xmlnodes.values() if node.tag=='TextureAtlas')
    regions=a.dictionaries[a.get(atlas,'mTextureRegions')]
    require(len(regions)==len(xml)==14,'atlas count')
    for child in xml:
        rect=regions[child.attrib['name']]&~7
        expected=tuple(float(child.attrib[n]) for n in ('x','y','width','height'))
        require(struct.unpack_from('<4d',a.m,rect+16)==expected,'atlas coordinates')
    assets=next(p for p,(name,_) in a.obj.items() if name=='Assets')
    frames=a.vectors[a.get(assets,'mcImages')]
    require(len(frames)==13 and all(a.obj[f][0]=='SubTexture' for f in frames),'frames')
    require(len(a.arrays[a.get(assets,'tips')])==52,'tips')
    require(a.files[a.appdir]/'const' in a.files.values(),'asset directory')
    print('OK Main sullo stage, 11 livelli GPU, 14 regioni XML, 13 fotogrammi, 52 suggerimenti, cartella const')

def main():
    import sys
    verify=sys.argv[1:]==['--check-loading']
    a=Air()
    root=boot(a)
    resize(a)
    g=Metal()
    try:
        test_surface(g)
        g.connect(a)
        if verify:verify_loading(a,root,g)
        return 0
    except Stop as e:
        print(e,a.failures)
        for row in a.history[-5:]:print(*map(hex,row),a.multinames.get(row[3]))
        return 2
    finally:
        print('Buffer richiesti e configurati:',g.configs)
        print('Texture verificate:',g.uploads)
        print('Main collegato:',bool(a.get(root,'main')))
        print('Gestori completati:',g.completed)
        g.close()
if __name__=='__main__':raise SystemExit(main())
