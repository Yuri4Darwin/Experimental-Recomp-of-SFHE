"""Local compatibility host for the supplied ARMv7 AOT image, not an AIR SDK."""
import xml.etree.ElementTree as ET
import mmap,time,os,sys,struct,subprocess,ctypes as C,collections,math
from pathlib import Path
here=Path(__file__).resolve().parent
os.chdir(here.parents[2]);sys.path.insert(0,str(here.parent))
import index as ix
from abi import U,H,Bridge
from functools import lru_cache
lib=C.CDLL(str(here/'air_core.dylib'))
lib.dispatch.argtypes=[U,U,C.POINTER(U),C.POINTER(C.c_uint64),C.c_void_p,H,C.POINTER(U)]
def read(m,p,t='I'):return struct.unpack_from('<'+t,m,p)[0]
def write(m,p,v,t='I'):struct.pack_into('<'+t,m,p,v)
def number_text(value):
 # AIR displays shortest round-trip digits in fixed notation for [1e-6,1e21).
 if math.isnan(value):return "NaN"
 if math.isinf(value):return "-Infinity" if value<0 else "Infinity"
 if not value:return "0"
 if value<0:return "-"+number_text(-value)
 mantissa,sep,exponent=repr(value).partition("e")
 if not sep:return mantissa.removesuffix(".0")
 power=int(exponent)
 if not -6<=power<21:return f"{mantissa}e{power:+d}"
 digits=mantissa.replace(".","")
 point=power+1
 if point<=0:return "0."+"0"*(-point)+digits
 if point>=len(digits):return digits.ljust(point,"0")
 return digits[:point]+"."+digits[point:]

@lru_cache(None)
def image():
 m=bytearray(1<<24);segments=[];sections={};off=28
 for _ in range(read(ix.b,16)):
  cmd,n=struct.unpack_from('<II',ix.b,off)
  if cmd==1:
   name,va,sz,fo,fs,prot,cur,ns=struct.unpack_from('<16s7I',ix.b,off+8)
   name=name.rstrip(b'\0').decode()
   assert fs<=sz and va+sz<=len(m) and fo+fs<=len(ix.b)
   m[va:va+fs]=ix.b[fo:fo+fs]
   segments.append((name,va,sz,fs,cur))
   for j in range(ns):
    sn,addr,size=struct.unpack_from('<16s16xII',ix.b,off+56+68*j)
    sections[sn.rstrip(b'\0').decode()]=(addr,size)
  off+=n
 assert segments[-1][1]+segments[-1][2]==0xc65000
 exe=str(ix.app/'Extraction HD')
 def entries(mode):
  data=subprocess.check_output(['xcrun','llvm-objdump','--macho','--'+mode,exe],text=True)
  return [s.split() for s in data.splitlines() if s.startswith('__')]
 # Preferred base, slide=0. Existing rebase entries already have correct values.
 rebases=entries('rebase')
 for row in rebases:
  assert row[3]=='pointer' and 0xa61000<=int(row[2],16)<0xbe2000
 stub={};addr,sz=sections['__picsymbolstub4']
 for l in subprocess.check_output(['otool','-Iv',exe],text=True).splitlines():
  if l.startswith('0x') and addr<=int(l.split()[0],16)<addr+sz:stub[l.split()[-1]]=int(l.split()[0],16)
 imports=[]
 for kind in ['bind','lazy-bind']:
  for r in entries(kind):
   p=int(r[2],16);name=r[-1];target=stub.get(name,0) if kind=='lazy-bind' else 0
   assert 0xa61000<=p<0xbe2000
   write(m,p,target);imports.append((p,name,target))
 a,n=sections['__mod_init_func']
 init=[read(m,p) for p in range(a,a+n,4)]
 return bytes(m),segments,len(rebases),imports,init
class Stop(Exception):pass
from platform_air import Platform,normalized
from assets_air import AssetsRuntime
class Air(Platform,AssetsRuntime):
 def __init__(self,clock_ns=time.monotonic_ns):
  self.clock_ns=clock_ns
  self.wall_offset=time.time_ns()-clock_ns();self.dates={}
  template,self.segments,self.rebases,self.imports,self.init=image()
  # Use the same bound as the translated loads and stores. Only touched pages
  # occupy physical memory, and the cached image contains no unused heap.
  capacity=lib.air_guest_capacity()
  if not len(template)<=capacity<=1<<29:raise Stop("Invalid guest memory capacity")
  self.m=mmap.mmap(-1,capacity,flags=mmap.MAP_PRIVATE|mmap.MAP_ANON)
  self.m[:len(template)]=template
  self.buffer=(C.c_ubyte*capacity).from_buffer(self.m)
  self.offline_services={}
  self.programs={}
  self.attr_cache={};self.decoded={}
  self.number_boxes={}
  self.pending_bones=[]
  self.effect_tracks={}
  self.cursor=0xc65000;self.obj={};self.vt={};self.types={};self.free=[];self.events=collections.deque()
  self.bridge=Bridge(self.m);self.bridge.next=0xe00000
  self.callback=H(self.foreign);self.stats=collections.Counter()
  self.core=self.alloc(1024);self.sentinel=self.alloc(256);self.put(self.core+180,self.sentinel);self.depth=0;self.checkpoints={};self.gc=self.alloc(4096);self.put(self.core+4,self.gc);self.put(self.core+116,self.gc);self.pool=self.alloc(512);self.methods=self.alloc(332+4*len(ix.addresses))
  # AvmCore NaN atom used by Stats_Chars.setPart for automatic atlas pivots.
  nan_box=self.alloc(8);write(self.m,nan_box,math.nan,'d');self.put(self.core+820,nan_box|7)
  # AIR's temporary allocation stack is separate from the translated ARM stack.
  segment=self.alloc(16);self.put(segment,0xe00000);self.put(segment+4,0xe80000)
  self.put(self.gc+2040,segment);self.put(self.gc+2044,0xe00000)
  self.put(self.pool+4,self.core)
  self.env=[]
  for j,x in enumerate(ix.addresses):
   env=self.alloc(32);info=self.alloc(48)
   self.put(env+8,info);self.put(info+24,self.pool);self.put(info+40,x)
   self.put(self.methods+332+j*4,env);self.env.append(env)
  desc=ix.pos+4096
  self.put(self.u(desc+60),self.methods)
  self.lazy={}
  records,ptrs,values,num=struct.unpack_from('<4I',self.m,desc+44)
  for i in range(num):
   mid,fn,arg=struct.unpack_from('<3I',self.m,records+12*i)
   assert mid<len(ix.addresses)
   self.lazy[i]=(mid,fn,arg)
   self.put(ptrs+4*i,values+4*i)
  self.values=values
  for record in ix.metadata:
   self.types.setdefault(record['name'],[]).append(record)
  # The Starling and DragonBones Tween classes share a short name.
  for record in self.types["Tween"]:
   self.types[record["qname"]]=[record]
  self.layouts={}
  for k in self.types:
   if len(self.types[k])==1:self.layout(k)
  self.vector_types={};self.specializations={};self.vectors={};self.modules=[];self.globals={};self.constants={}
  self.descriptors=[0xaac2c4,0xacf3a4,*range(0xaf0c84,0xaf16f1,92)]
  self.module_env={desc:self.env}
  for rec in self.descriptors:
   start,size,_,tab,count=struct.unpack_from('<5I',self.m,rec)
   assert self.u(start)==0x2e0010 and 0<count<10000
   self.modules.append((start,size,count))
   if rec==desc:continue
   pool=self.alloc(192);self.put(pool+4,self.core)
   vec=self.alloc(332+count*4);self.put(self.u(rec+60),vec)
   self.module_env[rec]=[]
   for i in range(count):
    env=self.alloc(32);info=self.alloc(48)
    self.put(env+8,info);self.put(info+24,pool);self.put(info+40,self.u(tab+i*4))
    self.put(vec+332+4*i,env);self.module_env[rec].append(env)
  for k,records in self.types.items():
   if len(records)!=1:continue
   fields={};size=24
   for name,t,_ in sorted(records[0]['static']['fields'],key=lambda x:0 if x[1] in ('int','uint','Boolean') else 2 if x[1]=='Number' else 1):
    fields[name]=(size,t);size+=8 if t=='Number' else 4
   g=self.alloc(32);cl=self.alloc(size);self.put(g+16,cl)
   self.globals[k]=(g,cl,fields);self.put(cl+4,0x40000000);self.put(g+4,0x40000000)
  self.traceglobal=self.alloc(32);self.tracefn=self.alloc(32);self.trace_count=0
  self.put(self.traceglobal+8,self.alloc(48))
  self.bindings={};self.closures={};self.listeners={};self.multinames={};self.qualified_names={}
  for i in range(len(ix.names)):
   ptr=self.u(self.u(desc+64)+4*i)
   if not ptr:break
   key=self.u(self.u(desc+68)+4*i)
   self.multinames[ptr]=ix.names[key]
   opts=ix.choices[key] or [ix.qualified[key]]
   if len(opts)==1:self.qualified_names[ptr]=normalized(opts[0])
  self.factories={}
  # The AGAL script exports three auxiliary classes after its main class.
  for cls,offset in (("OpCode",20),("Register",24),("Sampler",28)):
   g,cl,_=self.globals[cls];self.put(g+offset,cl)
  for k,(_,cl,_) in self.globals.items():
   vt=self.alloc(32);traits=self.alloc(32)
   self.put(cl+8,vt);self.put(vt+16,traits);self.put(traits+24,0xff000014)
   self.factories[cl]=k
  self._platform();self._scope();self.setup_assets();self._dispatch_table("String")
  # Class trait used by EventDispatcher.dispatchEvent to select bubbling.
  self.put(0xbd2124,self.globals["DisplayObject"][1])
  self.put(0xbdcb84,self.globals["Armature"][1])
  for i,(mid,fn,arg) in self.lazy.items():
   if fn==0x517980:self.put(values+i*4,self._definition(arg))
   if fn==0x5179e4:
    if arg not in self.constants:
     raw=ix.strings[arg].encode('utf-16le')
     ptr=self.alloc(24+len(raw)+2);self.put(ptr+4,0x40000000);self.put(ptr+16,len(raw)//2);self.put(ptr+20,1)
     self.put(ptr+8,ptr+24);self.m[ptr+24:ptr+24+len(raw)]=raw
     self.constants[arg]=ptr
    self.put(values+i*4,self.constants[arg])

  array_scope=self.alloc(32);self.put(array_scope+28,self.external["Array"][1]|1)
  self.put(self.module_env[self.platform_classes["Array"][0]][217]+12,array_scope)
  self.element_types=dict(self.factories)
  for name in ('Function','Array','starling.animation.IAnimatable','dragonBones.animation.IAnimatable','Number','uint','String','XML','flash.geom.Rectangle','flash.geom.Matrix'):
   if name in self.external:self.element_types[self.external[name][1]]=name
  self._dispatch_table('__AS3__.vec.Vector$object')
  self._dispatch_table('__AS3__.vec.Vector$double')
  self._dispatch_table("__AS3__.vec.Vector$uint")
  self.fixed=set();self.matrices3d={}
  self.vecvt=self.alloc(80);self.vecnative=self.alloc(80)
  vector_traits=self.alloc(16);self.put(self.vecvt+20,vector_traits);self.put(vector_traits+4,self.core)
  self.put(self.vecnative+72,0xff000008)
  self.put(self.vecnative+76,0xff00003c)
  for slot,token in [(5,0xff000004),(6,0xff000020),(7,0xff000024),(8,0xff000028)]:
   env=self.alloc(16);meta=self.alloc(48)
   self.put(self.vecvt+32+4*slot,env);self.put(env+8,meta);self.put(meta+40,token)
 def static(self,k,name,value=None):
  _,cl,fields=self.globals[k];off,t=fields[name];fmt='d' if t=='Number' else 'I'
  if value is not None:write(self.m,cl+off,value,fmt)
  return read(self.m,cl+off,fmt)
 def u(self,p):return read(self.m,p)
 def put(self,p,v):write(self.m,p,v&0xffffffff)
 def alloc(self,n):
  n=(n+15)&~15
  for i,(p,k) in enumerate(self.free):
   if k==n:
    del self.free[i];self.m[p:p+n]=bytes(n);return p
  p=self.cursor
  if p<0x1000000 and p+n>0xe00000:p=0x1000000
  if p+n>len(self.m):raise MemoryError('guest object heap')
  self.cursor=p+n;return p
 def layout(self,k):
  if k in self.layouts:return self.layouts[k]
  rows=self.types.get(k,[])
  if len(rows)!=1:return (116 if k=='flash.display.Sprite' else 48 if k=='flash.geom.Rectangle' else 16),{},{}
  r=rows[0];sz,fields,methods=self.layout(r['qparent'] if r['qparent'].startswith('flash.') else r['parent']);fields=fields.copy();methods=methods.copy()
  if k in ('Bone','Armature') and r['qparent']=='flash.events.EventDispatcher':
   sz=40  # Native dispatcher base in this AIR image.
  for name,ty,_ in sorted(r['fields'],key=lambda x:0 if x[1] in ('Boolean','int','uint') else 2 if x[1]=='Number' else 1):
   fields[name]=(sz,ty);sz+=8 if ty=='Number' else 4
  for name,kind,slot,j in r['methods']:
   if slot and kind in (1,2,3) and ix.addresses[j]:methods[slot]=(j,name,kind)
  self.layouts[k]=sz,fields,methods
  return self.layouts[k]
 def new(self,k,**attrs):
  if k not in self.layouts or k in ix.interfaces:raise Stop('ambiguous, unknown or interface class '+k)
  sz,fields,methods=self.layouts[k]
  if k not in self.vt:
   base=self.platform_parent(k)
   n=max(self._dispatch_table(base),default=0) if base.startswith('flash.') else 0
   vt=self.alloc(36+4*max(n,max(methods,default=0)));self.vt[k]=self._base(k,vt)
   for slot,(j,_,_) in methods.items():self.put(vt+32+4*slot,self.env[j])
   if k=="StarlingDisplayBridge":self.put(vt+32,0xff000040)
  p=self.alloc(max(512,sz));self.obj[p]=(k,max(512,sz));self.put(p+8,self.vt[k]);self.put(p+4,0x40000000)
  if k=='Bone':self.pending_bones.append(p)
  for name,val in attrs.items():self.set(p,name,val)
  return p
 def set(self,p,name,val):
  off,t=self.layouts[self.obj[p][0]][1][name]
  if t=='Number':write(self.m,p+off,val,'d')
  else:self.put(p+off,val)
 def get(self,p,name):
  off,t=self.layouts[self.obj[p][0]][1][name]
  return read(self.m,p+off,'d' if t=='Number' else 'i' if t=='int' else 'I')
 def rect(self,x,y,w,h):
  if not hasattr(self,'rectvt'):self.rectvt=self.u(self._display('flash.geom.Rectangle')+8)
  p=self.alloc(48);self.put(p+8,self.rectvt);self.obj[p]=('Rectangle#host',48);self.host_types[p]='flash.geom.Rectangle'
  struct.pack_into('<4d',self.m,p+16,x,y,w,h);return p
 def vector(self,items):
  p=self.alloc(32);self.obj[p]=('Vector#host',32);self.vectors[p]=list(items)
  self.put(p,self.vecnative);self.put(p+8,self.vecvt);return p
 def numeric_resize(self,p,n):
  # ARM AOT accesses the element count and inline data through vector+24.
  fmt,size=('d',8) if self.vector_types[p]=='Number' else ('I',4)
  old=self.vectors[p]
  if not 0<=n<=65536:raise ValueError('vector length')
  if self.u(p+24) and len(old)==n:return old
  buf=self.u(p+24)
  capacity=self.u(buf+4) if buf else 0
  reuse=bool(buf and n<=capacity)
  if not reuse:
   capacity=min(65536,max(8,n,2*capacity))
   buf=self.alloc(8+size*capacity)
   self.put(buf+4,capacity)
  elif n>len(old):
   self.m[buf+8+size*len(old):buf+8+size*n]=bytes(size*(n-len(old)))
  self.put(buf,n)
  data=memoryview(self.m)[buf+8:buf+8+size*n].cast(fmt)
  if not reuse:
   for i in range(min(n,len(old))):data[i]=old[i]
  self.put(p+24,buf);self.vectors[p]=data
  return data
 def effect_visible(self,bridge):
  # A newly built effects slot has an atlas image before its first animation
  # frame. Do not show that placeholder on movements with no effects track.
  if self.pending_bones:
   pending=[]
   for bone in self.pending_bones:
    if self.obj.get(bone,('',))[0]!='Bone':continue
    name=self.get(bone,'name')
    target=self.get(bone,'_displayBridge')
    if not name or not target:pending.append(bone);continue
    if self.string(name)=='effects':self.effect_tracks[target]=bone
   self.pending_bones=pending
  bone=self.effect_tracks.get(bridge)
  if not bone or self.obj.get(bone,('',))[0]!='Bone' or self.get(bone,'_displayBridge')!=bridge:return True
  tween=self.get(bone,'_tween')
  return bool(tween and self.get(tween,'_movementBoneData') and not self.get(tween,'_isPause'))
 def stats_property(self,r,obj,name):
  field=self.layouts[self.obj[obj][0]][1].get(name)
  if not field:return 99
  value=self.get(obj,name)
  if field[1]=='String':r[0]=value|2
  elif field[1]=='Array':r[0]=value|1
  # Object slots already hold a tagged atom, including nested enemy attributes.
  elif field[1]=='Object':r[0]=value
  elif field[1] in ('uint','int','Number'):
   if field[1]!='Number' and -(1<<28)<=value<1<<28:r[0]=(value<<3|6)&0xffffffff
   else:
    box=self.alloc(8);write(self.m,box,value,'d');r[0]=box|7
  else:return 99
  return 0
 def foreign(self,site,k,r,mem):
  self.stats[k]+=1
  if k==0xff000040 and 68<=r[0]<=72:
   r[0]-=64;return 0
  try:
   if k in (0x24ed50,0x24e6e8) and r[2] not in self.multinames and r[13]<=r[2]<=len(self.m)-4:
    # Armory swipes construct field names on the guest stack.
    obj=r[1]&~7
    key=self.u(r[2])
    if key in self.decoded or key in self.constants.values():
     name=self.string(key)
     if k==0x24e6e8:
      # Store the tagged value directly, just like a named property write.
      if self.obj.get(obj,("",))[0]=="Object#host" and obj in self.dictionaries:
       self.dictionaries[obj][name]=r[3];r[0]=4;return 0
     elif obj in self.dictionaries:
      r[0]=self.dictionaries[obj].get(name,4);return 0
     elif self.obj.get(obj,("",))[0].startswith("Stats_"):
      result=self.stats_property(r,obj,name)
      if result!=99:return result
   if k in (0x3534a4,0x353404,0x51b69c,0x51fc74,0x51dc80,0x244bbc,0x51bb44,0x5357bc,0x2316c4,0x24506c,0x51c598,0x51c78c,0x51bf64,0x51d2b0,0x51a9d0,0x51c37c,0x51d7dc,0x234ffc,0x2276b0,0x24b8b8,0x1cb59c,0x24ed50,0x51a85c,0x51add8):
    result=self.asset_service(k,r)
    if result!=99:return result
   if k in (0x24ed50,0x24e6e8) and self.host_types.get(r[1]&~7)=='flash.geom.Point':
    axis=self.multinames.get(r[2])
    if axis not in ('x','y'):return 99
    addr=(r[1]&~7)+16+8*int(axis=='y')
    if k==0x24ed50:
     box=self.alloc(8);self.m[box:box+8]=self.m[addr:addr+8];r[0]=box|7;return 0
    atom=r[3]
    if atom&7==6:value=C.c_int32(atom).value>>3
    elif atom&7==7:value=read(self.m,atom&~7,'d')
    else:return 1
    write(self.m,addr,value,'d');r[0]=4;return 0
   if k==0x24ed50 and r[1]&~7==self.parse_global and self.multinames.get(r[2])=='parseFloat':
    r[0]=self.parse_function|1;return 0
   if k==0x51a85c and r[1] in self.factories and r[2]==0x1a000000:
    atom=self.u(r[13])
    if atom&7!=1:return 1
    target=self.factories[r[1]]
    actual=self.obj.get(atom&~7,(None,))[0]
    while actual!=target and actual in self.types:actual=self.types[actual][0]['parent']
    if atom!=1 and actual!=target:return 1
    r[0]=atom;return 0
   if k==0x51a85c and r[1] in self.factories and r[2]==0x11000000:
    value=self.u(r[13])
    if value and self.obj.get(value,(None,))[0]!=self.factories[r[1]]:return 1
    r[0]=value|1;return 0
   if k==0x51a85c and r[1]==self.parse_function and r[2] in (0x11000000,0x1a000000):
    value=self.xmlattrs[self.u(r[13])&~7]
    p=self.alloc(8);struct.pack_into('<d',self.m,p,float(value or 'nan'))
    r[0]=p|7;return 0
   if k==0x24ed50 and r[1]&~7==self.nan_global and self.multinames.get(r[2])=="isNaN":
    r[0]=self.nan_function|1;return 0
   if k==0x51a85c and r[1]==self.nan_function and r[2]==0x16000000:
    r[0]=13 if math.isnan(read(self.m,r[13],"d")) else 5;return 0
   if k==0x24ed50 and r[1]&~7==self.timer_global:
    if self.multinames.get(r[2])!='getTimer':return 1
    r[0]=self.timer_function|1;return 0
   if k==0x24b8b8 and r[1]&~7==self.external["flash.display3D.Program3D"][1]:
    r[0]=r[1]&~7;return 0
   if k==0x1cb59c and r[1]==self.external["flash.display3D.Program3D"][1]:
    r[0]=int(r[0]&~7 in self.programs);return 0
   if k==0x24b8b8 and r[1]&~7==self.external['Function'][1]:
    r[0]=r[1]&~7;return 0
   if k==0x1cb59c and r[1]==self.external['Function'][1]:
    r[0]=int(r[0]&~7 in self.closures);return 0
   if k==0x51a85c and r[1] in self.closures and r[2]==0x11000000:
    receiver,j=self.closures[r[1]];event=self.u(r[13])
    actual=self.obj.get(event,('',))[0]
    while actual!='Event' and actual in self.types:actual=self.types[actual][0]['parent']
    if self.depth>=9 or ix.signatures[j][:2]!=('void',['Event']) or actual!='Event':return 1
    self.call(j,receiver,event);r[0]=4;return 0
   if k==0x51a85c and r[1]==self.timer_function:
    if r[2]!=0x10000000:return 1
    elapsed=(self.clock_ns()-self.start_ns)//1000000
    if elapsed>=1<<28:return 1
    r[0]=(elapsed<<3)|6;return 0
   if k==0x24ed50 and r[1]&~7==self.definition_global:
    if self.multinames.get(r[2])!='getDefinitionByName':return 1
    r[0]=self.definition_function|1;return 0
   if k==0x51a85c and r[1]==self.definition_function:
    if r[2]!=0x15000000:return 1
    name=self.string(self.u(r[13])).replace('::','.')
    if name!='flash.desktop.NativeApplication':return 1
    r[0]=self.app_class|1;return 0
   if k==0x51add8 and r[3]==self.app_class|1:
    if self.string(r[2])!='nativeApplication':return 1
    r[0]=self.application|1;return 0
   if k==0x51c598 and not r[1] and (r[2]&~7 in self.children or r[2]&~7 in self.factories):
    r[0]=r[2]&~7;return 0
   if k==0x51cff0 and r[3]==0xa1000000 and self.multinames.get(r[1])=="UpdateGame":
    pool=r[2]&~7;game=self.u(r[13]+4)
    if self.obj.get(pool,("",))[0]!="Pooler" or self.obj.get(game,("",))[0]!="Game":return 1
    self.send(pool,"UpdateGame",game);r[0]=4;return 0
   if k==0x51cff0 and r[3]==0xa1000000 and self.multinames.get(r[1])=="copyFrom":
    dst=r[2]&~7;src=self.u(r[13]+4)
    if any(self.host_types.get(p)!="flash.geom.Matrix" for p in (src,dst)):return 1
    self.m[dst+16:dst+64]=self.m[src+16:src+64];r[0]=4;return 0
   if k==0x51cff0 and r[3]==0xa1000000 and self.multinames.get(r[1])=="Triggered":
    self.send(r[2]&~7,"Triggered",self.u(r[13]+4));r[0]=4;return 0
   if k==0x51cff0 and r[3] in (0xa8660000,0xa7660000) and self.multinames.get(r[1]) in ("TouchDown","TouchUp","TouchMove"):
    obj,idx,x,y=struct.unpack_from("<IIdd",self.m,r[13])
    if obj!=r[2] or obj&~7 not in self.obj:return 1
    self.send(obj&~7,self.multinames[r[1]],idx,x,y);r[0]=4;return 0
   if k==0x51cff0 and r[3]==0xa0000000 and self.multinames.get(r[1])=="setFall":
    coin=r[2]&~7
    if self.obj.get(coin,("",))[0]!="Coin":return 99
    self.send(coin,"setFall")
    r[0]=4;return 0
   if k==0x51cff0 and r[3]==0xa9000000 and self.multinames.get(r[1])=="setActive":
    # Player.takeCover may revisit a wave after an enemy slot was cleared.
    if site==0x47292c and r[2]==1:
     r[0]=4;return 0
    enemy=r[2]&~7
    if self.obj.get(enemy,("",))[0]!="Enemy":return 99
    self.send(enemy,"setActive",int(bool(self.u(r[13]+4))))
    r[0]=4;return 0
   if k==0x51cff0 and r[3] in (0xa0000000,0xa9000000) and self.multinames.get(r[1])=="removeFromParent" and r[2]&~7 in self.obj:
    self.send(r[2]&~7,"removeFromParent",self.u(r[13]+4) if r[3]==0xa9000000 else 0);r[0]=4;return 0
   if k==0x51cff0 and r[3]==0xa0000000 and self.multinames.get(r[1]) in ("Update","destroy","dispose","removed") and r[2]&~7 in self.obj:
    self.send(r[2]&~7,self.multinames[r[1]]);r[0]=4;return 0
   if k==0x51cff0 and r[3]==0xa5300000 and r[2]&~7 in self.obj and self.multinames.get(r[1]) in ("addEventListener","removeEventListener"):
    receiver,name,fn=struct.unpack_from("<3I",self.m,r[13])
    if receiver!=r[2] or fn not in self.closures:return 1
    self.send(receiver&~7,self.multinames[r[1]],name,fn);r[0]=4;return 0
   if k==0x51cff0 and self.multinames.get(r[1])=="addChildAt" and r[3]==0xaa600000:
    parent,child,index=struct.unpack_from("<IId",self.m,r[13])
    if parent!=r[2] or child&~7 not in self.obj or not index.is_integer():return 1
    r[0]=self.send(parent&~7,"addChildAt",child&~7,int(index))|1;return 0
   if k==0x51cff0 and self.multinames.get(r[1])=='addChild' and r[3] in (0xa1000000,0xaa000000):
    parent,child=struct.unpack_from('<2I',self.m,r[13])
    if r[3]==0xaa000000:child&=~7
    if parent!=r[2] or parent&~7 not in self.obj or child not in self.obj or self.depth>=19:return 1
    r[0]=self.send(parent&~7,'addChild',child)|1;return 0
   if k==0x51cff0 and r[2]==self.application|1:
    if self.multinames.get(r[1])!='addEventListener' or r[3]!=0xa5397900:return 1
    target,name,fn,capture,priority,weak=struct.unpack_from('<6I',self.m,r[13])
    if target!=r[2] or capture or priority or weak>1 or fn not in self.closures:return 1
    listeners=self.listeners.setdefault((self.application,self.string(name)),[])
    if self.closures[fn] not in listeners:listeners.append(self.closures[fn])
    r[0]=4;return 0
   if k==0x1c5b38 and r[0]==self.core:
    value=struct.unpack('<d',struct.pack('<II',r[1],r[2]))[0]
    if value.is_integer() and -(1<<28)<=value<(1<<28) and (value or not r[2]):
     r[0]=(int(value)<<3)|6
    else:
     # Number atoms are immutable. Use raw bits to preserve -0 and NaN payloads.
     key=(r[1],r[2])
     p=self.number_boxes.get(key)
     if p is None:
      p=self.alloc(8);struct.pack_into('<II',self.m,p,*key)
      if len(self.number_boxes)<8192:self.number_boxes[key]=p
     r[0]=p|7
    return 0
   if k==0x24ed50 and r[1]&~7==getattr(self,'stage3d',None) and self.multinames.get(r[2])=='requestContext3D':
    if not self.context_function:self.context_function=self._display('Function')
    r[0]=self.context_function|1;return 0
   if k==0x24ed50 and (r[1]&~7 in self.xmlnodes or r[1]&~7 in self.xml_lists):
    src=r[1]&~7;name=self.multinames.get(r[2])
    if not name:return 1
    nodes=[self.xmlnodes[src]] if src in self.xmlnodes else [self.xmlnodes[x&~7] for x in self.arrays[src]]
    p=self._display('XMLList');self.xml_lists.add(p);self.arrays[p]=[]
    if any(name in n.attrib for n in nodes):
     self.xmlattrs[p]=''.join(n.get(name,'') for n in nodes)
    for child in (child for n in nodes for child in n if child.tag==name):
     x=self._display('XML');self.xmlnodes[x]=child;self.arrays[p].append(x|1)
    r[0]=p|1;return 0
   if k==0x1cd7c4 and r[0]&7==2 and r[0]&~7 in self.constants.values():
    text=self.string(r[0]&~7).strip()
    try:r[0]=int(float(text))&0xffffffff
    except (ValueError,OverflowError):r[0]=0
    return 0
   if k in (0x1cd7c4,0x2fa100,0x1cd66c) and r[int(k==0x2fa100)]&~7 in self.xmlattrs:
    text=self.xmlattrs[r[int(k==0x2fa100)]&~7].strip()
    try:n=float(text or '0')
    except ValueError:n=float('nan')
    if k==0x1cd7c4:r[0]=int(n)&0xffffffff if math.isfinite(n) else 0;return 0
    if k==0x1cd66c:r[0],r[1]=struct.unpack("<II",struct.pack("<d",n));return 0
    if n.is_integer() and -(1<<28)<=n<1<<28:r[0]=(int(n)<<3|6)&0xffffffff
    else:
     p=self.alloc(8);write(self.m,p,n,'d');r[0]=p|7
    return 0
   if k in (0x1cd7c4,0x2fa100,0x1cd66c):return 99
   if k==0x221d58 and site==0x1c9a9c and r[3]==0 and self.u(r[13])==15:
    value=struct.unpack('<d',struct.pack('<2I',r[1],r[2]))[0]
    r[0]=self.intern(number_text(value));return 0
   if k==0x1c9908 and r[1] in (5,13):
    r[0]=self.intern("true" if r[1]==13 else "false");return 0
   if k==0x1c9908 and r[1]&~7 not in self.xmlattrs:return 99
   if k==0x1c9908 and r[1]&~7 in self.xmlattrs:
    r[0]=self.intern(self.xmlattrs[r[1]&~7]);return 0
   if k==0x51a85c and r[1]==self.external['XML'][1] and r[2] in (0x1a000000,0x15000000):
    if r[2]==0x15000000:text=self.string(self.u(r[13]))
    else:
     raw=self.bytearrays.get(self.u(r[13])&~7,b'')
     if not raw.startswith(b'\xff\xfe'):return 1
     text=raw.decode('utf-16')
    if '<!DOCTYPE' in text:return 1
    try:node=ET.fromstring(text)
    except ET.ParseError:return 1
    p=self._display('XML');self.xmlnodes[p]=node
    r[0]=p|1;return 0
   if k==0x51c598 and r[2]&~7 in self.bytearrays and r[2]&7==1 and not r[1]:
    r[0]=r[2]&~7;return 0
   if k==0x24ed50 and r[1]&~7==self.int_global and self.multinames.get(r[2])=="parseInt":
    r[0]=self.int_function|1;return 0
   if k==0x51c598 and r[2]&~7 in self.xmlnodes and not r[1]:
    r[0]=r[2]&~7;return 0
   if k==0x51a85c and r[1]==self.context_function:
    if r[2]!=0x15500000:return 1
    mode,profile=[self.string(self.u(r[13]+offset)) for offset in (0,4)]
    self.context_requests.append((self.stage3d,mode,profile))
    r[0]=4;return 0
   if k==0x418070 and r[0]==self.globals['UT'][1]:
    # The original thousands separator helper uses an unsupported string operation.
    value=struct.unpack('<d',struct.pack('<2I',r[1],r[2]))[0]
    if value.is_integer() and 0<=value<1e15:
     r[0]=self.intern(format(int(value),','));r[15]=r[14];return 0
    return 99
   if k==0x248608 and r[0] in self.constants.values():
    start,end=struct.unpack('<2d',struct.pack('<4I',*r[1:4],self.u(r[13])))
    text=self.string(r[0]);r[0]=self.intern(text[int(start):int(end)]);return 0
   if k==0x51c6e8 and r[0]&~7==self.external['Array'][1]:
    r[0]&=~7;return 0
   if k==0x13d9a4 and r[1]&~7 in self.arrays:
    seq=self.arrays[r[1]&~7]
    if any(v&7!=2 for v in seq):return 1
    sep=',' if r[2]==4 else self.string(r[2]&~7)
    r[0]=self.intern(sep.join(self.string(v&~7) for v in seq));return 0
   if k==0x1381c4:
    if r[2]!=0x86:return 99
    number=struct.unpack("<d",struct.pack("<II",*r[:2]))[0]
    if not number.is_integer():return 1
    r[0]=self.intern(format(int(number),"x"));return 0
   if k==0x519a6c and not r[1] and r[2] in self.text_fields:r[0]=r[2];return 0
   if k==0x51f60c and self.multinames.get(r[1])=="TextFormat":
    font,size,color,bold,italic,underline,url,target,align=struct.unpack_from("<Id7I",self.m,r[13])
    p=self._display("flash.text.TextFormat")
    self.formats[p]=dict(font=self.string(font),size=size,color=color,bold=bold,italic=italic,underline=underline,align=self.string(align))
    r[0]=p;return 0
   if k==0x18a2a4 and self.host_types.get(r[0])=="flash.geom.Matrix":
    angle=struct.unpack("<d",struct.pack("<2I",*r[1:3]))[0]
    c,s=math.cos(angle),math.sin(angle)
    for off in (16,32,48):
     x,y=struct.unpack_from("<2d",self.m,r[0]+off)
     struct.pack_into("<2d",self.m,r[0]+off,x*c-y*s,x*s+y*c)
    r[0]=4;return 0
   if k==0x365cc0 and r[0]==self.context:
    return 0 if self.gpu.bind(self,"setTextureAt",r) else 1
   if k==0x269a84:
    if self.vector_types.get(r[0])!="uint":return 99
    seq=self.vectors[r[0]];idx=r[1]
    if idx==len(seq) and r[0] not in self.fixed:seq=self.numeric_resize(r[0],idx+1)
    if idx>=len(seq):return 1
    seq[idx]=r[2];r[0]=4;return 0
   if k==0x535678 and r[0] in self.arrays:
    seq=self.arrays[r[0]];idx=r[1]
    if idx>=65536:return 1
    if idx>=len(seq):seq.extend([4]*(idx+1-len(seq)))
    seq[idx]=r[2];r[0]=4;return 0
   if k==0x51e278:
    p=r[2]&~7
    if p not in self.arrays:return 99
    r[0]=self.arrays[p][r[1]] if r[1]<len(self.arrays[p]) else 4;return 0
   if k in (0x51a4ec,0x51ffa8):
    p=r[3]&~7
    if p not in self.arrays:return 99
    r[0]=self.arrays[p][r[2]] if r[2]<len(self.arrays[p]) else 4;return 0
   if k==0x51ef48 and r[2] in self.dictionaries and r[1]&7==2:
    r[0]=self.dictionaries[r[2]].get(self.string(r[1]&~7),4);return 0
   if k in (0x51d2b0,0x51cff0) and r[3]==0xaa000000 and self.multinames.get(r[1]) in ("getChildIndex","removeChild"):
    parent=r[2]&~7;child=self.u(r[13]+4)&~7
    if self.obj.get(parent,("",))[0]!="Sprite" or child not in self.obj:return 1
    if self.multinames[r[1]]=="removeChild":r[0]=self.send(parent,"removeChild",child,0)|1
    else:r[0]=(self.send(parent,"getChildIndex",child)<<3)|6
    return 0
   if k==0x51cff0 and r[3]==0xaa000000 and self.multinames.get(r[1])=="returnItem" and self.obj.get(r[2]&~7,("",))[0]=="Pooler":
    self.send(r[2]&~7,"returnItem",self.u(r[13]+4));r[0]=4;return 0
   if k==0x51d2b0 and r[3]==0xa0000000 and self.multinames.get(r[1])=="getItem" and self.obj.get(r[2]&~7,("",))[0]=="Pooler":
    r[0]=self.send(r[2]&~7,"getItem");return 0
   if k==0x51d2b0 and r[3]==0xa5000000 and self.multinames.get(r[1])=="getRegion":
    p=r[2]&~7
    if self.obj.get(p,("",))[0] not in ("TextureAtlas","StarlingTextureAtlas"):return 1
    r[0]=self.send(p,"getRegion",self.u(r[13]+4))|1;return 0
   if k==0x51cff0 and r[3]==0xa7000000 and self.multinames.get(r[1])=='push':
    items=self.arrays.get(r[2]&~7)
    if items is None:return 99
    if len(items)>=65536 or self.u(r[13])!=r[2]:return 1
    items.append(self.import_atom(C.c_int32(self.u(r[13]+4)).value))
    r[0]=4;return 0
   if k==0x51d2b0 and self.multinames.get(r[1])=='indexOf':
    t=r[2]&~7
    if r[3]==0xa5000000 and r[2]&7==2:
     # String.indexOf returns a signed atom measured in UTF-16 code units.
     text=self.string(t).encode("utf-16-le","surrogatepass")
     needle=self.string(self.u(r[13]+4)).encode("utf-16-le","surrogatepass")
     idx=text.find(needle)
     while idx>=0 and idx%2:idx=text.find(needle,idx+1)
     r[0]=self.import_atom(idx//2);return 0
    if r[3] in (0xa8000000,0xa6000000,0xa7000000) and t in self.arrays:
     arg=read(self.m,r[13]+4,{0xa6000000:'d',0xa7000000:'i',0xa8000000:'I'}[r[3]])
     def matches(v):
      if v&7==6:return C.c_int32(v).value>>3==arg
      return v&7==7 and read(self.m,v&~7,'d')==arg
     idx=next((i for i,v in enumerate(self.arrays[t]) if matches(v)),-1)
     r[0]=(idx<<3|6)&0xffffffff;return 0
   if k==0x51d2b0 and r[3]==0xa7000000 and self.multinames.get(r[1])=='substr' and r[2]&7==2:
    start=C.c_int32(self.u(r[13]+4)).value
    data=self.string(r[2]&~7).encode('utf-16-le','surrogatepass')
    if start<0:start=max(0,len(data)//2+start)
    r[0]=self.intern(data[2*start:].decode('utf-16-le','surrogatepass'))|2;return 0
   if k==0x51d2b0 and r[3] in (0xaa000000,0xaaa00000) and self.multinames.get(r[1])=='slice':
    args=struct.unpack_from('<2I' if r[3]==0xaaa00000 else '<I',self.m,r[13]+4)
    if any(v&7!=6 for v in args):return 1
    indices=[C.c_int32(v).value>>3 for v in args]
    text=self.string(r[2]&~7)
    r[0]=self.intern(text[indices[0]:indices[1] if len(indices)==2 else None])|2;return 0
   if k==0x246be8:
    text,needle=self.string(r[0]),self.string(r[1])
    if not text.isascii():return 1
    r[0]=text.find(needle,max(0,C.c_int32(r[2]).value))&0xffffffff;return 0
   if k==0x248b08:
    start,end=struct.unpack("<dd",struct.pack("<4I",r[1],r[2],r[3],self.u(r[13])))
    text=self.string(r[0])
    if not (0<=start<=end) or not text.isascii():return 1
    r[0]=self.intern(text[int(start):int(end)]);return 0
   dynamic_match=k==0x51d2b0 and r[3]==0xaa000000 and self.multinames.get(r[1])=='match'
   if dynamic_match or (k==0x2452cc and r[0]==self.external['String'][1]):
    string,regex=struct.unpack_from('<2I',self.m,r[13]) if dynamic_match else r[1:3]
    if regex&~7 not in self.regex:return 1
    text=self.string(string&~7);pattern,flags=self.regex[regex&~7]
    match=pattern.search(text)
    if not match:r[0]=int(dynamic_match);return 0
    values=[m.group() for m in pattern.finditer(text)] if 'g' in flags else [match.group(),*match.groups()]
    p=self._display('Array')
    self.arrays[p]=[self.intern(x)|2 if x is not None else 4 for x in values]
    r[0]=p|int(dynamic_match);return 0
   if k in (0x51d2b0,0x51cff0) and r[3]==0xaa000000 and self.multinames.get(r[1]) in ("getChildIndex","removeChild"):
    parent=r[2]&~7;child=self.u(r[13]+4)&~7
    if self.obj.get(parent,("",))[0]!="Sprite" or child not in self.obj:return 1
    if self.multinames[r[1]]=="removeChild":r[0]=self.send(parent,"removeChild",child,0)|1
    else:r[0]=(self.send(parent,"getChildIndex",child)<<3)|6
    return 0
   if k==0x51cff0 and r[3]==0xaa000000 and self.multinames.get(r[1])=="returnItem" and self.obj.get(r[2]&~7,("",))[0]=="Pooler":
    self.send(r[2]&~7,"returnItem",self.u(r[13]+4));r[0]=4;return 0
   if k==0x51d2b0 and r[3]==0xa0000000 and self.multinames.get(r[1])=="getItem" and self.obj.get(r[2]&~7,("",))[0]=="Pooler":
    r[0]=self.send(r[2]&~7,"getItem");return 0
   if k==0x51d2b0 and r[3]==0xa5000000 and self.multinames.get(r[1])=='search':
    text=self.string(r[2]&~7);needle=self.string(self.u(r[13]+4))
    r[0]=(text.find(needle)*8+6)&0xffffffff;return 0
   if k==0x244f90 and r[0]==self.external['String'][1]:
    text=self.string(r[1])
    if r[2]&7==2:idx=text.find(self.string(r[2]&~7))
    elif r[2]&~7 in self.regex:
     match=self.regex[r[2]&~7][0].search(text)
     idx=match.start() if match else -1
    else:return 1
    r[0]=idx&0xffffffff;return 0
   if k==0x51f334:
    atom=self.u(r[13])
    if self.multinames.get(r[1])=='String' and r[2]==0x1a000000 and atom&7==2:
     r[0]=atom&~7;return 0
    return 99
   if k==0x51b140 and self.multinames.get(r[1])=="Array" and r[2]==0x18000000:
    n=self.u(r[13])
    if n>65536:return 1
    p=self._display("Array");self.arrays[p]=[4]*n;r[0]=p;return 0
   if k==0x51f974 and r[3] in self.arrays:
    if r[2]>=len(self.arrays[r[3]]):return 1
    self.arrays[r[3]][r[2]]=self.u(r[13]);r[0]=4;return 0
   if k==0x51c78c and self.factories.get(r[1])=="Pooler" and r[2]==0x11280000:
    game,cls,n=struct.unpack_from("<3I",self.m,r[13])
    if self.obj.get(game,("",))[0]!="Game" or cls not in self.factories or n>65536:return 1
    p=self.new("Pooler");self.call(1261,p,game,cls,n);r[0]=p|1;return 0
   if k==0x51c78c and r[1] in self.factories and r[2]==0x21000000:
    cls=self.factories[r[1]];ctor=self.types[cls][0]["ctor"];game=self.u(r[13])
    if ix.signatures[ctor][1]==["Game"] and self.obj.get(game,("",))[0]=="Game":
     p=self.new(cls);self.call(ctor,p,game);r[0]=p|1;return 0
   if k==0x51c78c and self.factories.get(r[1]) in ('Cutscene','Menu','Game') and r[2]==0x21000000:
    parent=self.u(r[13])
    if self.obj.get(parent,('',))[0]!='Main':return 1
    cls=self.factories[r[1]];p=self.new(cls);self.call(self.types[cls][0]['ctor'],p,parent)
    r[0]=p|1;return 0
   if k==0x51c78c and r[1] in self.factories and r[2]==0x10000000:
    name=self.factories[r[1]];ctor=self.types[name][0]['ctor']
    if ix.signatures[ctor][1] or self.depth>=8:return 1
    p=self.new(name);self.call(ctor,p);r[0]=p|1;return 0
   if k==0x51c598 and r[1] in self.factories and r[2]&~7 in self.obj:
    actual=self.obj[r[2]&~7][0];target=self.factories[r[1]]
    while actual!=target and actual in self.types:actual=self.types[actual][0]["parent"]
    if actual!=target:return 1
    r[0]=r[2]&~7;return 0
   if k==0x51c598 and not r[1] and r[2]&7==1 and r[2]&~7 in self.obj:
    r[0]=r[2]&~7;return 0
   if k==0x51c78c and self.factories.get(r[1])=='Event' and r[2]==0x159a0000:
    p=self.new('Event')
    self.call(self.types['Event'][0]['ctor'],p,*struct.unpack_from('<3I',self.m,r[13]))
    r[0]=p|1;return 0
   if k==0x51d2b0 and self.multinames.get(r[1])=='resolvePath' and r[3] in (0xa5000000,0xaa000000):
    base=self.files.get(r[2]&~7)
    if base is None or self.u(r[13])!=r[2]:return 1
    relative=Path(self.string(self.u(r[13]+4)&~7))
    if relative.is_absolute() or '..' in relative.parts:return 1
    try:
     path=(base/relative).resolve(strict=True)
     path.relative_to(self.files[self.appdir])
    except (OSError,ValueError,RuntimeError):return 1
    p=self._display('flash.filesystem.File');self.files[p]=path;r[0]=p|1;return 0
   if k==0x51d2b0 and self.multinames.get(r[1])=='reset' and r[3]==0xa59a0000:
    p=r[2]&~7
    if self.obj.get(p,('',))[0]!='Event' or self.u(r[13])!=r[2]:return 1
    r[0]=self.send(p,'reset',*struct.unpack_from('<3I',self.m,r[13]+4))|1;return 0
   if k==0x51c598 and self.obj.get(r[2]&~7,('',))[0] in ('Event','Rectangle#host','SubTexture','ConcreteTexture') and not r[1]:
    r[0]=r[2]&~7;return 0
   if k==0x51c300 and self.multinames.get(r[1])=='mRootClass' and self.obj.get(r[2],('',))[0]=='Starling':
    name=self.factories.get(self.get(r[2],'mRootClass'))
    if name!='Main' or self.depth>=6:return 1
    if not getattr(self,'main_classes_ready',False):
     for cls in ('Sprite','Assets',name):self.call(self.types[cls][0]['cctor'],self.globals[cls][1])
     self.main_classes_ready=True
    p=self.new(name);self.call(self.types[name][0]['ctor'],p)
    r[0]=p|1;return 0
   if k in (0x51d490,0x51dc80,0x51bb44,0x51afb8):
    if k in (0x51afb8,0x51dc80):
     tags=self.m[r[1]:r[1]+32].hex().split('0',1)[0]
     if not tags or len(tags)>64:return 1
    else:tags=f'{r[1]:08x}'.rstrip('0')
    if set(tags)-set('13456789a'):return 99
    count=max(0,len(tags)+tags.count('6')-2)
    words=iter([r[2],r[3],*struct.unpack_from(f'<{count}I',self.m,r[13])])
    atoms=[]
    for tag in tags:
     v=next(words)
     if tag=='6':
      ptr=self.alloc(8);self.put(ptr,v);self.put(ptr+4,next(words));atom=ptr|7
     elif tag in '78':
      n=C.c_int32(v).value if tag=='7' else v
      if not -(1<<28)<=n<1<<28:return 1
      atom=(n<<3|6)&0xffffffff
     elif tag=='9':atom=13 if v else 5
     elif tag=='5':atom=v|2
     elif tag=='3':
      if v not in self.closures and v not in self.local_functions:return 1
      atom=v|1
     elif tag=='4':
      if v not in self.arrays:return 1
      atom=v|1
     elif tag=='1':atom=v|1
     else:atom=v
     atoms.append(atom)
    if k in (0x51bb44,0x51afb8):
     if len(tags)%2 or any(t!='5' for t in tags[::2]):return 1
     p=self._display('Object');self.obj[p]=('Object#host',256)
     self.dictionaries[p]={self.string(key&~7):value for key,value in zip(atoms[::2],atoms[1::2])}
     r[0]=p|1;return 0
    # Armature.getBones passes an empty, read-only argument list to concat.
    # The returned vector remains a distinct copy for every call.
    if site==0x428534 and not atoms and hasattr(self,'empty_concat_args'):
     r[0]=self.empty_concat_args;return 0
    p=self._display('Array');self.arrays[p]=atoms
    if site==0x428534 and not atoms:self.empty_concat_args=p
    data=self.alloc(4+4*len(atoms));self.put(p+20,data)
    struct.pack_into('<%dI'%len(atoms),self.m,data+4,*atoms)
    r[0]=p;return 0
   if k==0x5358ec and r[0] in self.arrays:
    r[0]=len(self.arrays[r[0]]);return 0
   if k==0x2277c4 and 0xe80000<=r[1]<=0xfffffc and 0xe80000<=r[2]<=0xfffffc:
    p=self.u(r[1])&~7
    seq=self.arrays.get(p,self.dictionaries.get(p,self.vectors.get(p)))
    if seq is None:return 99
    i=self.u(r[2])
    if i>=len(seq):
     self.put(r[1],1);self.put(r[2],0);r[0]=0
    else:self.put(r[2],i+1);r[0]=1
    return 0
   if k==0x5189cc and self.u(r[13]) in self.vectors:
    p=self.u(r[13]);idx=struct.unpack('<d',struct.pack('<2I',r[2],r[3]))[0]
    if self.vector_types.get(p) not in self.types or not idx.is_integer() or not 0<=idx<len(self.vectors[p]):return 1
    r[0]=self.vectors[p][int(idx)]|1;return 0
   if k==0x144550 and self.vector_types.get(r[0])=="Bone" and r[1]&~7 in self.closures:
    from functools import cmp_to_key
    obj,mid=self.closures[r[1]&~7]
    if ix.signatures[mid][1]!=["Bone","Bone"]:return 1
    def compare(x,y):return C.c_int32(self.call(mid,obj,x,y)).value
    self.vectors[r[0]].sort(key=cmp_to_key(compare));return 0
   if k==0x144550 and self.vector_types.get(r[0])=='XML' and r[1]&~7 in self.local_functions:
    from functools import cmp_to_key
    fn=r[1]&~7
    if ix.signatures[self.local_functions[fn][0]][:2]!=('int',['XML','XML']):return 1
    items=self.vectors[r[0]]
    def compare(x,y):return C.c_int32(self.invoke_local(fn,0,x,y)).value
    items[:]=sorted(items,key=cmp_to_key(compare));return 0
   if k==0x144550 and self.vector_types.get(r[0])=='String' and r[1]==14:
    self.vectors[r[0]].sort(key=lambda ptr:self.string(ptr).lower())
    return 0
   if k==0x227a78 and r[1]&~7 in self.dictionaries:
    if not r[2]:return 1
    key=list(self.dictionaries[r[1]&~7])[r[2]-1]
    r[0]=(self.intern(key)|2) if isinstance(key,str) else key|1
    return 0
   if k==0x2279ac and r[1]&~7 in self.dictionaries and r[2]:
    r[0]=list(self.dictionaries[r[1]&~7].values())[r[2]-1];return 0
   if k==0x2279ac and r[1]&~7 in self.vectors:
    p=r[1]&~7
    if not r[2] or self.vector_types.get(p) in ('Number','uint'):return 1
    r[0]=self.vectors[p][r[2]-1]|(2 if self.vector_types.get(p)=='String' else 1);return 0
   if k==0x2279ac and r[1]&~7 in self.arrays:
    if not r[2]:return 1
    r[0]=self.arrays[r[1]&~7][r[2]-1];return 0
   if k==0x51c598 and self.context and r[2]==self.context|1 and not r[1]:
    r[0]=self.context;return 0
   if k==0x51fb64 and self.vector_types.get(r[2]&~7)=='String':
    items=self.vectors[r[2]&~7]
    if r[1]>=len(items) or r[3] not in self.constants.values():return 1
    items[r[1]]=r[3];r[0]=4;return 0
   if k==0x36f744 and r[0]==self.external['flash.filesystem.File'][1]:
    r[0]=self.intern('app:/');return 0
   if k==0x36e988 and r[0]==self.external['flash.filesystem.File'][1]:
    if self.string(r[1])!='app:/' or r[2] or r[3]:return 1
    if not hasattr(self,'appdir'):
     self.appdir=self._display('flash.filesystem.File')
     self.files={self.appdir:ix.app.resolve(strict=True)}
    r[0]=self.appdir;return 0
   if k==0x1956d4 and self.obj.get(r[0],('',))[0]=='Rectangle#host':
    r[0]=self.rect(*struct.unpack_from('<4d',self.m,r[0]+16));return 0
   if k==0x195d98 and all(self.obj.get(p,('',))[0]=='Rectangle#host' for p in (r[0],r[1])):
    x,y,w,h=struct.unpack_from('<4d',self.m,r[0]+16)
    u,v,s,t=struct.unpack_from('<4d',self.m,r[1]+16)
    l=max(x,u);top=max(y,v);width=min(x+w,u+s)-l;height=min(y+h,v+t)-top
    r[0]=self.rect(l,top,width,height) if width>0 and height>0 else self.rect(0,0,0,0)
    return 0
   if k==0x24f0d4 and r[2]&~7 in self.dictionaries and r[1]&7==6:
    r[0]=13 if (r[1]>>3) in self.dictionaries[r[2]&~7] else 5;return 0
   if k==0x24f0d4 and r[2]&~7 in self.dictionaries and r[1]&7==2:
    key=self.string(r[1]&~7)
    r[0]=13 if key in self.dictionaries[r[2]&~7] else 5
    return 0
   if k==0x51c598 and r[2]&~7 in self.dictionaries and not r[1]:
    r[0]=r[2]&~7;return 0
   if k==0x24b8b8 and r[1]&~7==self.external['flash.utils.Dictionary'][1]:
    r[0]=r[1]&~7;return 0
   if k==0x1cb59c and r[1]==self.external['flash.utils.Dictionary'][1]:
    r[0]=int(r[0]&~7 in self.dictionaries);return 0
   if k==0x51f1e8 and r[2] in self.dictionaries and r[1] in self.children:
    r[0]=self.dictionaries[r[2]].get(r[1],4);return 0
   if k in (0x51e3b8,0x51e4cc) and r[3]&~7 in self.dictionaries:
    value=self.u(r[13])
    if value and value not in self.xmlnodes and value not in self.programs and value not in self.sounds and value not in self.dictionaries and self.vector_types.get(value)!='Function' and value not in self.obj:return 1
    self.dictionaries[r[3]&~7][self.string(r[2])]=value|1;r[0]=4;return 0
   if k==0x22865c and r[1]&~7 in self.dictionaries:
    key=self.u(r[13]+4)
    if key&7!=1 or key&~7 not in self.children or r[3]&~7 not in self.dictionaries:return 1
    self.dictionaries[r[1]&~7][key&~7]=r[3];r[0]=4;return 0
   if k==0x51ed08 and r[3] in self.xmlattrs:
    r[0]=(r[3]|1) if r[2]==0 and self.xmlattrs[r[3]] else 4;return 0
   if k in (0x51c1a8,0x51ed08) and r[3] in self.xml_lists:
    seq=self.arrays[r[3]];r[0]=seq[r[2]] if r[2]<len(seq) else 4;return 0
   if k==0x51e844 and self.obj.get(r[3],('',))[0].startswith('Stats_'):
    return self.stats_property(r,r[3],self.string(r[2]))
   if k==0x51e844 and r[3] in self.xmlnodes:
    # Attribute selections on these immutable parsed XML nodes are read-only.
    key=(r[3],r[2])
    if key not in self.attr_cache:
     p=self._display("XMLList")
     self.xmlattrs[p]=self.xmlnodes[r[3]].get(self.string(r[2]),"")
     self.attr_cache[key]=p
    r[0]=self.attr_cache[key]|1;return 0
   if k in (0x51e844,0x51fd88) and r[3] in self.dictionaries:
    mapping=self.dictionaries[r[3]];key=self.string(r[2])
    if k==0x51e844:r[0]=mapping.get(key,4)
    else:mapping[key]=self.u(r[13]);r[0]=4
    return 0
   if k==0x51fa70 and r[2]&~7 in self.vector_types:
    typ=self.vector_types[r[2]&~7]
    if len(self.vectors[r[2]&~7])!=1:return 1
    if typ=='Function':
     if r[3] not in self.closures:return 1
    else:
     actual=self.obj.get(r[3],("",))[0]
     while actual!=typ and actual in self.types:actual=self.types[actual][0]["parent"]
     if actual!=typ:return 1
    self.vectors[r[2]&~7][0]=r[3];r[0]=4;return 0
   if k==0x24b8b8 and r[1]&~7 in self.specializations.values():
    r[0]=r[1]&~7;return 0
   if k==0x1cb59c and r[1] in self.specializations.values():
    typ=next(self.element_types[e] for e,c in self.specializations.items() if c==r[1])
    r[0]=int(self.vector_types.get(r[0]&~7)==typ);return 0
   if k in (0x51959c,0x519804) and r[1]==self.external['__AS3__.vec.Vector'][1]:
    element=r[2]
    if element not in self.element_types:return 1
    if element not in self.specializations:
     cls=self.alloc(32);self.put(cls+4,0x40000000)
     self.specializations[element]=cls
     self.element_types[cls]="Vector.<"+self.element_types[element]+">"
    r[0]=self.specializations[element];return 0
   if k==0x51ab3c and r[2]==0xa1000000 and r[1]&~7 in self.factories:
    cls=self.factories[r[1]&~7];ctor=self.types[cls][0]["ctor"];parent=self.u(r[13])
    if ix.signatures[ctor][1]!=[self.obj.get(parent,("",))[0]]:return 1
    p=self.new(cls);self.call(ctor,p,parent);r[0]=p|1;return 0
   if k in (0x51c78c,0x51ab3c) and r[1]&~7 in self.specializations.values():
    if r[2]==(0x10000000 if k==0x51c78c else 0xa0000000):length=0
    elif r[2]==(0x17000000 if k==0x51c78c else 0xa7000000):length=self.u(r[13])
    else:return 1
    if r[3] or length>4096:return 1
    p=self.vector([0]*length)
    self.vector_types[p]=next(self.element_types[e] for e,c in self.specializations.items() if c==r[1]&~7)
    if self.vector_types[p] in ('Number','uint'):self.numeric_resize(p,len(self.vectors[p]))
    r[0]=p|1;return 0
   if k==0x24b8b8 and r[1]&~7 in self.factories:
    r[0]=r[1]&~7;return 0
   if k==0x1cb59c and r[1] in self.factories:
    actual=self.obj.get(r[0]&~7,('',))[0]
    while actual in self.layouts:
     if actual==self.factories[r[1]]:r[0]=1;return 0
     actual=self.types[actual][0]['parent']
    r[0]=0;return 0
   if k==0x51c598 and r[2]<=4:r[0]=0;return 0
   if k==0x51c598 and r[2]&~7 in self.vector_types:
    if r[1] or r[2]&7!=1:return 1
    r[0]=r[2]&~7;return 0
   if k==0x9cdd48:
    if not 0xe80000<=r[0]<0x1000000:return 1
    self.checkpoints[r[0]]=(site,tuple(r[:16]));r[0]=0;return 0
   if k==0xff000044 and r[1]==4:
    obj=self.u(r[2])&~7
    if self.obj.get(obj,("",))[0]!="SubTextureData":return 1
    for i,atom in enumerate(struct.unpack_from("<4I",self.m,r[2]+4)):
     if atom&7==6:value=C.c_int32(atom).value>>3
     elif atom&7==7:value=read(self.m,atom&~7,"d")
     else:return 1
     write(self.m,obj+16+8*i,value,"d")
    r[0]=4;return 0
   if k==0xff00002c:
    obj=self.u(r[2])&~7
    if obj not in self.obj or r[1]:return 1
    self.event_dispatchers.add(obj);r[0]=4;return 0
   if k==0xff00001c:
    if r[1] or (self.u(r[2])&~7) not in self.obj:return 1
    r[0]=4;return 0
   if k==0xff000018:
    obj=self.u(r[2])&~7
    if obj not in self.obj or r[0] not in self.supers or self.depth>=20:return 1
    j=self.supers[r[0]];params=ix.signatures[j][1]
    if r[1]!=len(params):return 1
    args=[]
    for i,t in enumerate(params):
     atom=self.u(r[2]+4*(i+1))
     if t=='Number':
      if atom&7==6:args.append(float(C.c_int32(atom).value>>3))
      elif atom&7==7 and 4096<=atom<len(self.m):args.append(read(self.m,atom&~7,'d'))
      else:return 1
      continue
     if t=='Boolean' and atom not in (5,13):return 1
     if t in ('int','uint') and atom&7!=6:return 1
     args.append(C.c_int32(atom).value>>3 if t in ('Boolean','int','uint') else atom if t in ('Object','*') else atom&~7)
    self.call(j,obj,*args);r[0]=4;return 0
   if k==0x51d2b0 and r[2]&~7 in self.xmlattrs and self.multinames.get(r[1])=='toString' and r[3]==0xa0000000:
    r[0]=self.intern(self.xmlattrs[r[2]&~7])|2;return 0
   if k==0x2adfd4 and r[1]==0 and r[2] in self.multinames:
    r[0]=0;return 0
   if k==0x24e6e8 and r[1]&~7 in self.dictionaries and r[2] in self.multinames:
    self.dictionaries[r[1]&~7][self.multinames[r[2]]]=r[3];r[0]=4;return 0
   if k==0x1c8464 and r[1] in self.constants.values():
    r[0]=self.intern(self.string(r[1]));return 0
   if k==0x24e6e8 and r[1]&~7 in self.factories:
    cls=self.factories[r[1]&~7];key=self.string(self.u(r[2]));value=r[3]
    _,typ=self.globals[cls][2][key]
    if typ=='Object':v=value
    elif typ=='Boolean' and value in (5,13):v=int(value==13)
    elif typ in ('int','uint') and value&7==6:v=(C.c_int32(value).value>>3)&0xffffffff
    elif typ=='Array' and value&~7 in self.arrays:v=value&~7
    else:return 1
    self.static(cls,key,v);r[0]=4;return 0
   if k==0x51d2b0 and r[2]&~7 in self.xml_lists and self.multinames.get(r[1])=='attribute' and r[3]==0xa5000000:
    name=self.string(self.u(r[13]+4))
    p=self._display('XMLList')
    self.xmlattrs[p]=''.join(self.xmlnodes[x&~7].get(name,'') for x in self.arrays[r[2]&~7])
    r[0]=p|1;return 0
   if k==0xff000034 and r[0] in self.dictionaries:
    self.dictionaries[r[0]][r[1]]=r[2];r[0]=4;return 0
   if k==0xff000038 and r[0] in self.dictionaries:
    r[0]=self.dictionaries[r[0]].get(r[1],4);return 0
   if k==0xff000030 and r[0] in self.bytearrays:
    raw=self.bytearrays[r[0]];idx=r[1]
    r[0]=(raw[idx]<<3|6) if idx<len(raw) else 4;return 0
   if k==0x51a85c and r[1]==self.int_function and r[2]==0x11000000:
    value=self.xmlattrs[self.u(r[13])&~7]
    try:n=int(value)
    except ValueError:
     ptr=self.alloc(8);write(self.m,ptr,float('nan'),'d');r[0]=ptr|7;return 0
    if not -(1<<28)<=n<1<<28:return 1
    r[0]=(n<<3|6)&0xffffffff;return 0
   if k==0x51ed08 and r[3] in self.dictionaries:
    r[0]=self.dictionaries[r[3]].get(r[2],4);return 0
   if k==0x520458 and r[3] in self.dictionaries:
    self.dictionaries[r[3]].pop(self.string(r[2]),None);r[0]=1;return 0
   if k==0x519a6c and not r[1] and r[2] in self.vector_types:
    r[0]=r[2];return 0
   if k==0x3569dc and r[0]==self.external['flash.desktop.NativeApplication'][1]:
    r[0]=self.application;return 0
   if k==0x356f78 and r[0]==self.application:
    if r[2] not in self.closures:return 1
    listeners=self.listeners.setdefault((self.application,self.string(r[1])),[])
    if self.closures[r[2]] not in listeners:listeners.append(self.closures[r[2]])
    r[0]=4;return 0
   if k in (0x3a1900,0x3a1a88,0x392ef8,0x393028,0x39ace4,0x39af6c):
    # Milkman Games AIR extension singletons. No network or purchase APIs.
    name={0x3a1900:'GameCenter',0x3a1a88:'GameCenter',0x392ef8:'StoreKit',0x393028:'StoreKit',0x39ace4:'RateBox',0x39af6c:'RateBox'}[k]
    if name not in self.offline_services:
     prefix='com.milkmangames.nativeextensions.'+('' if name=='RateBox' else 'ios.')
     self.offline_services[name]=self._display(prefix+name)
    r[0]=self.offline_services[name];return 0
   if k in (0x3a4280,0x395594):
    if r[0]!=self.offline_services.get('GameCenter' if k==0x3a4280 else 'StoreKit'):return 1
    r[0]=0;return 0
   if k in (0x39c36c,0x39c47c) and r[0]==self.offline_services.get('RateBox'):
    r[0]=4;return 0
   if k==0x143978 and r[0] in self.vector_types and r[3] in self.arrays:
    if r[1]&7!=6 or r[2]&7!=6 or r[0] in self.fixed:return 1
    seq=self.vectors[r[0]];typ=self.vector_types[r[0]]
    if typ in ("uint","Number"):return 1
    start=C.c_int32(r[1]).value>>3;count=max(0,C.c_int32(r[2]).value>>3)
    if start<0:start=max(0,len(seq)+start)
    items=[]
    for atom in self.arrays[r[3]]:
     actual=self.obj.get(atom&~7,("",))[0]
     while actual!=typ and actual in self.types:actual=self.types[actual][0]["parent"]
     if actual!=typ or atom&7!=1:return 1
     items.append(atom&~7)
    p=self.vector(seq[start:start+count]);self.vector_types[p]=typ
    seq[start:start+count]=items;r[0]=p|1;return 0
   if k==0x141f38 and r[0] in self.vector_types and r[1] in self.arrays:
    typ=self.vector_types[r[0]];items=list(self.vectors[r[0]])
    if typ in ("Number","uint"):return 99
    for atom in self.arrays[r[1]]:
     if self.vector_types.get(atom&~7)!=typ:return 1
     items.extend(self.vectors[atom&~7])
    if len(items)>65536:return 1
    p=self.vector(items);self.vector_types[p]=typ;r[0]=p|1;return 0
   if k==0x13fbb0 and r[0] in self.arrays:
    seq=self.arrays[r[0]];r[0]=seq.pop(0) if seq else 4;return 0
   if k==0x13fd84 and r[0] in self.arrays and r[3] in self.arrays:
    seq=self.arrays[r[0]];args=self.arrays[r[3]]
    if len(args)!=r[1] or len(args)<2 or any(x&7!=6 for x in args[:2]):return 1
    start,count=(C.c_int32(x).value>>3 for x in args[:2])
    if start<0:start=max(0,len(seq)+start)
    end=start+max(0,count)
    out=self._display("Array");self.arrays[out]=seq[start:end]
    seq[start:end]=args[2:];r[0]=out;return 0
   if k==0x13ffd8 and r[0] in self.arrays:
    seq=self.arrays[r[0]];item=r[1];start=C.c_int32(r[2]).value>>3
    if start<0:start=max(0,len(seq)+start)
    def equal(x):return item==x or (item&7==2 and x&7==2 and self.string(item&~7)==self.string(x&~7))
    r[0]=next((i for i in range(start,len(seq)) if equal(seq[i])),0xffffffff);return 0
   if k==0x13ff2c and r[0] in self.arrays and r[1]&7==2 and r[2]==(16<<3|6):
    key=self.string(r[1]&~7)
    def numeric_field(atom):
     v=self.dictionaries[atom&~7][key]
     if v&7==6:return C.c_int32(v).value>>3
     if v&7==7:return read(self.m,v&~7,"d")
     raise ValueError("non numeric sortOn")
    items=self.arrays[r[0]];items[:]=sorted(items,key=numeric_field);r[0]|=1;return 0
   if k==0x51e770 and (r[3] in self.factories or r[3] in self.obj):
    key=self.string(r[2])
    if r[3] in self.factories:
     cls=self.factories[r[3]]
     _,typ=self.globals[cls][2][key];v=self.static(cls,key)
    else:
     cls=self.obj[r[3]][0]
     _,typ=self.layouts[cls][1][key];v=self.get(r[3],key)
    if typ=='Boolean':r[0]=13 if v else 5
    elif typ in ('int','uint'):r[0]=(v<<3|6)&0xffffffff
    elif typ=='Object':r[0]=v
    elif typ=='String':r[0]=v|2
    elif typ=='Number':
     ptr=self.alloc(8);write(self.m,ptr,v,'d');r[0]=ptr|7
    else:r[0]=v|1
    return 0
   if k==0x51dce0 and r[3]&~7 in self.dictionaries:
    self.dictionaries[r[3]&~7][self.string(r[2])]=self.u(r[13]);r[0]=4;return 0
   if k==0x1c8c54 and r[1]&7==2 and r[1]&~7 in self.constants.values():
    r[0]=self.intern(self.string(r[1]&~7));return 0
   if k==0x2adfd4 and r[1]==0 and self.u(r[2]) in self.constants.values():
    r[0]=0;return 0
   if k==0x24e6e8 and r[1]&~7 in self.obj:
    p=r[1]&~7;prop=self.multinames.get(r[2]);atom=r[3]
    if prop=="texture" and self.obj[p][0]=="Image" and atom&7==1 and self.obj.get(atom&~7,("",))[0] in ("SubTexture","ConcreteTexture"):
     self.send(p,prop,atom&~7,kind=3);r[0]=4;return 0
    if prop=="game" and atom&7==1 and self.obj.get(atom&~7,("",))[0]=="Game" and self.layout(self.obj[p][0])[1].get(prop,(0,""))[1]=="Game":
     self.set(p,prop,atom&~7);r[0]=4;return 0
    if prop=="color" and self.obj[p][0] in ("Image","Quad") and atom&7==6:
     self.send(p,prop,atom>>3,kind=3);r[0]=4;return 0
    if self.obj[p][0] in ("TextField","Image","Button","Sprite") and prop in ("visible","touchable","enabled") and atom in (5,13):
     if site==0x4e6cb4 and prop=="visible" and atom==13 and not self.effect_visible(r[8]):atom=5
     self.send(p,prop,int(atom==13),kind=3);r[0]=4;return 0
    if self.obj[p][0] in ("TextField","Button") and prop=="text" and atom&7==2:
     self.send(p,prop,atom&~7,kind=3);r[0]=4;return 0
    if "mPivotX" in self.layouts.get(self.obj[p][0],(0,{}))[1] and prop in ("width","height","x","y","scaleX","scaleY","alpha","pivotX","pivotY","rotation"):
     if atom&7==6:number=C.c_int32(atom).value>>3
     elif atom&7==7:number=read(self.m,atom&~7,"d")
     else:return 1
     self.send(p,prop,number,kind=3);r[0]=4;return 0
    p=r[1]&~7;key=self.string(self.u(r[2]));value=r[3]
    field=self.layouts.get(self.obj[p][0],(0,{}))[1].get(key)
    if not field:return 1
    if field[1] in ('int','uint','Number','Boolean'):
     if value&7==6:v=C.c_int32(value).value>>3
     elif value&7==7:v=read(self.m,value&~7,'d')
     elif value in (5,13):v=int(value==13)
     else:return 1
     if field[1]!='Number':v=int(v)&0xffffffff
    elif field[1]=='String' and value&7==2:v=value&~7
    else:return 1
    self.set(p,key,v);r[0]=4;return 0
   if k==0x51cff0 and r[2]&~7 in self.image_info and self.multinames.get(r[1])=='removeEventListener' and r[3]==0xa5a00000:
    receiver,name,fn=struct.unpack_from('<3I',self.m,r[13])
    if receiver!=r[2]:return 1
    info=self.image_info[receiver&~7];event=self.string(name)
    if info.get(event)==fn&~7:del info[event]
    r[0]=4;return 0
   if k==0x24ed50 and r[1]&~7 in self.image_info and self.multinames.get(r[2])=='content':
    r[0]=self.image_info[r[1]&~7]['content']|1;return 0
   if k==0x34cdc0 and r[0] in self.open_saves:
    self.flush_save(r[0]);r[0]=self.intern("flushed");return 0
   if k==0x34ccec and r[0] in self.save_data_by_id:
    self.open_saves.discard(r[0]);r[0]=4;return 0
   if k==0x383350 and r[0] in self.image_loaders and r[2] in self.loader_contexts:
    info=self.image_loaders[r[0]]
    if r[1] not in self.bytearrays or 'complete' not in self.image_info[info]:return 1
    if self.bytearrays[r[1]][:3] in (b"CWS",b"FWS"):self.pending_swf.append((info,r[1]))
    else:self.pending_io.append((info,None,r[1]))
    r[0]=4;return 0
   if k==0x51b3c4 and r[3]&~7 in self.dictionaries and r[2]&7==2:
    r[0]=self.dictionaries[r[3]&~7].get(self.string(r[2]&~7),4);return 0
   if k==0xff000014 and r[0]==self.external['flash.system.LoaderContext'][1]:
    p=self._display('flash.system.LoaderContext');self.loader_contexts.add(p);r[0]=p;return 0
   if k==0x1896b4 and r[0] in self.loader_contexts:
    if r[1] or r[3] or r[2] not in (0,getattr(self,'domain',0)):return 1
    self.props[r[0],'applicationDomain']=r[2]
    r[0]=4;return 0
   if k==0xff000014:
    if r[0] not in self.factories:return 1
    if self.factories[r[0]]=='StarlingFactory' and not self.static('BaseFactory','_loaderContext'):
     self.call(self.types['BaseFactory'][0]['cctor'],self.globals['BaseFactory'][1])
    r[0]=self.new(self.factories[r[0]]);return 0
   if k==0x51c458:
    if self.multinames.get(r[1])=="Point" and r[2] in (0x17700000,0x17800000,0x18800000,0x16600000):
     fmt="".join({6:"d",7:"i",8:"I"}[(r[2]>>shift)&15] for shift in (24,20))
     p=self._display("flash.geom.Point");struct.pack_into("<2d",self.m,p+16,*struct.unpack_from("<"+fmt,self.m,r[13]))
     r[0]=p;return 0
    q=self.qualified_names.get(r[1])
    if q=='XML' and r[2]==0x11000000:
     raw=self.bytearrays.get(self.u(r[13]),b'')
     try:
      text=raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig')
      if '<!DOCTYPE' in text:return 1
      node=ET.fromstring(text)
     except (UnicodeError,ET.ParseError):return 1
     p=self._display(q);self.xmlnodes[p]=node;r[0]=p;return 0
    if q=='flash.display.Loader' and r[2]==0x10000000:
     p=self._display(q);info=self._display('flash.display.LoaderInfo')
     self.image_loaders[p]=info;self.image_info[info]={'loader':p};r[0]=p;return 0
    if q=="flash.utils.ByteArray" and r[2]==0x10000000:
     p=self._display(q);self.bytearrays[p]=b"";r[0]=p;return 0
    if q=="XMLList" and r[2]==0x10000000:
     p=self._display(q);self.xml_lists.add(p);self.arrays[p]=[];r[0]=p;return 0
    if q=="flash.geom.ColorTransform" and r[2]==0x10000000:
     p=self._display(q);struct.pack_into("<8d",self.m,p+16,1,1,1,1,0,0,0,0);r[0]=p;return 0
    if q=="flash.sensors.Accelerometer" and r[2]==0x10000000:
     p=self._display(q);self.event_dispatchers.add(p);r[0]=p;return 0
    if q=='flash.net.URLRequest' and r[2]==0x15000000:
     url=self.string(self.u(r[13]))
     if not url.startswith('app:/'):return 1
     p=self._display(q);self.requests[p]=url;r[0]=p;return 0
    if q=="flash.text.TextField" and r[2]==0x10000000:
     p=self._display(q);self.text_fields[p]={};r[0]=p;return 0
    if q=="Date" and r[2]==0x10000000:
     p=self._display(q);self.dates[p]=(self.wall_offset+self.clock_ns())//1000000;r[0]=p;return 0
    if q=="flash.net.LocalConnection" and r[2]==0x10000000:
     r[0]=self._display(q);return 0
    if q=='flash.net.URLLoader' and r[2]==0x10000000:
     p=self._display(q);self.loaders[p]={};r[0]=p;return 0
    if q=='flash.media.Sound' and r[2]==0x10000000:
     p=self._display(q);self.sounds[p]=None;r[0]=p;return 0
    if q=='flash.media.SoundTransform' and r[2]==0x10000000:
     p=self._display(q);self.sound_transforms[p]={'volume':1.,'pan':0.};r[0]=p;return 0
    if q=='flash.display.BitmapData' and r[2] in (0x17797000,0x16697000):
     w,h,transparent,fill=struct.unpack_from('<4I' if r[2]==0x17797000 else '<2d2I',self.m,r[13]);w,h=int(w),int(h)
     if not (0<w<=2048 and 0<h<=2048 and transparent==1 and fill==0):return 1
     p=self._display(q);self.scratch_bitmaps[p]={'size':(w,h)}
     r[0]=p;return 0
    if q=="flash.geom.Matrix" and r[2]==0x17777760:
     p=self._display(q);args=struct.unpack_from("<5id",self.m,r[13])
     struct.pack_into("<6d",self.m,p+16,*args);r[0]=p;return 0
    if q=='flash.geom.Matrix' and r[2]==0x16776000:
     p=self._display(q);args=struct.unpack_from('<diid',self.m,r[13])
     struct.pack_into('<6d',self.m,p+16,*args,0,0)
     r[0]=p;return 0
    if q=='flash.geom.Matrix3D' and r[2]==0x10000000:
     p=self._display(q)
     self.matrices3d[p]=[float(i%5==0) for i in range(16)]
     r[0]=p;return 0
    if q=='flash.utils.Dictionary' and r[2] in (0x10000000,0x19000000):
     weak=self.u(r[13]) if r[2]==0x19000000 else 0
     if weak>1:return 1
     p=self._display(q);self.dictionaries[p]={}
     if not hasattr(self,'dict_native'):
      self.dict_native=self.alloc(80);self.put(self.dict_native+76,0xff000034);self.put(self.dict_native+72,0xff000038)
     self.put(p,self.dict_native)
     if weak:self.weak_keys.add(p)
     traits=self.alloc(144);self.put(traits+4,self.core);self.put(self.u(p+8)+20,traits);self.put(traits+132,16)
     r[0]=p;return 0
    if q in ('flash.display.Sprite','flash.geom.Point') and r[2]==0x10000000:
     r[0]=self._display(q)
     return 0
    if q=='flash.geom.Matrix' and r[2]==0x10000000:
     p=self._display('flash.geom.Matrix')
     struct.pack_into('<6d',self.m,p+16,1,0,0,1,0,0)
     r[0]=p;return 0
    if self.multinames.get(r[1])!='Rectangle':return 99
    if r[2]==0x10000000:r[0]=self.rect(0,0,0,0);return 0
    signature=f'{r[2]:08x}'
    if signature[0]!='1' or signature[5:]!='000' or set(signature[1:5])-{'6','7'}:return 99
    fmt='<'+''.join('d' if x=='6' else 'i' for x in signature[1:5])
    r[0]=self.rect(*struct.unpack_from(fmt,self.m,r[13]));return 0
   if k in (0x51c300,0x24b8b8,0x1cb59c):return self.bitmap_call(k,r)
   if k==0x24a868 and r[1]>=4096 and r[2]<65536 and r[1]+r[2]<=len(self.m):
    r[0]=self.intern(self.m[r[1]:r[1]+r[2]].decode('utf8'));return 0
   if k==0x24a1d4 and r[0] in self.constants.values() and r[1] in self.constants.values():
    r[0]=self.intern(self.string(r[0])+self.string(r[1]));return 0
   if k==0x24ed50 and r[1]&~7!=self.traceglobal:
    obj=r[1]&~7;name=self.multinames.get(r[2])
    if not name:return 99
    if name=="remove" and self.layouts.get(self.obj.get(obj,("",))[0],(0,{}))[1].get(name,(0,None))[1]=="Boolean":
     r[0]=13 if self.get(obj,name) else 5;return 0
    if self.obj.get(obj,("",))[0].startswith("Stats_"):
     if name in self.layouts[self.obj[obj][0]][1]:return self.stats_property(r,obj,name)
    if self.obj.get(obj,("",))[0]=="Enemy":
     if name=="stats":
      r[0]=self.get(obj,"stats")|1;return 0
     if name=="dead":
      # Cover checks read a uint state, including values above one.
      return self.stats_property(r,obj,name)
    if name=="length" and obj in self.arrays:
     r[0]=(len(self.arrays[obj])<<3)|6;return 0
    if name in ("pivotX","pivotY","transformationMatrix","width","height","x","y","scaleX","scaleY","alpha") and "mPivotX" in self.layouts.get(self.obj.get(obj,(None,))[0],(0,{}))[1]:
     value=self.send(obj,name,kind=2)
     if name=="transformationMatrix":r[0]=value|1
     elif value.is_integer() and abs(value)<1<<28:r[0]=(int(value)<<3)|6
     else:
      box=self.alloc(8);write(self.m,box,value,"d");r[0]=box|7
     return 0
    if name=="parent" and "mParent" in self.layouts.get(self.obj.get(obj,(None,))[0],(0,{}))[1]:
     r[0]=self.send(obj,name,kind=2)|1;return 0
    if name=="numChildren" and self.obj.get(obj,(None,))[0]=="Sprite":
     r[0]=(self.send(obj,name,kind=2)<<3)|6;return 0
    if name=="name" and self.obj.get(obj,(None,))[0]=="Button":
     r[0]=self.send(obj,"name",kind=2)|2;return 0
    if obj in self.obj:
     try:mid=self.resolve(obj,name)
     except (Stop,KeyError):return 99
    else:
     cls=next((key for key,v in self.globals.items() if v[1]==obj),None)
     if not cls:return 99
     matches=[j for n,t,_,j in self.types[cls][0]['static']['methods'] if n==name and t==1]
     if len(matches)!=1:return 99
     mid=matches[0]
    if (obj,mid) not in self.bindings:
     ptr=self._display('Function');self.bindings[obj,mid]=ptr;self.closures[ptr]=(obj,mid)
    r[0]=self.bindings[obj,mid]|1;return 0
   if k==0x24ed50 and r[1]&~7==self.traceglobal:
    r[0]=self.tracefn|1;return 0
   if k==0x51a85c and r[1]==self.tracefn:
    self.trace_count+=1;r[0]=4;return 0
   if k==0xff000010 or k in self.native:return self._platform_call(site,k,r)
   if k==0xff000020:
    data=self.vectors[r[0]];n=r[1]
    if n>65536 or (r[0] in self.fixed and n!=len(data)):return 1
    if self.vector_types.get(r[0]) in ('Number','uint'):self.numeric_resize(r[0],n)
    else:del data[n:];data.extend([0]*(n-len(data)))
    r[0]=4;return 0
   if k==0xff000024:r[0]=int(r[0] in self.fixed);return 0
   if k==0xff000028:
    if r[0] not in self.vectors or r[1]>1:return 1
    (self.fixed.add if r[1] else self.fixed.discard)(r[0]);r[0]=4;return 0
   if k==0xff000004:r[0]=len(self.vectors[r[0]]);return 0
   if k==0xff00003c and self.vector_types.get(r[0]) in self.types:
    seq=self.vectors[r[0]];idx=r[1];item=r[2]&~7;typ=self.vector_types[r[0]]
    actual=self.obj.get(item,("",))[0]
    while actual!=typ and actual in self.types:actual=self.types[actual][0]["parent"]
    if actual!=typ or idx>=65536:return 1
    if idx==len(seq) and r[0] not in self.fixed:seq.append(item)
    elif idx<len(seq):seq[idx]=item
    else:return 1
    r[0]=4;return 0
   if k==0xff00003c and self.vector_types.get(r[0])=="Number":
    seq=self.vectors[r[0]];idx=r[1];atom=r[2]
    if atom&7==6:value=C.c_int32(atom).value>>3
    elif atom&7==7 and 4096<=atom<len(self.m):value=read(self.m,atom&~7,'d')
    else:return 1
    if idx==len(seq) and r[0] not in self.fixed:seq=self.numeric_resize(r[0],idx+1)
    if idx>=len(seq):return 1
    seq[idx]=value;r[0]=4;return 0
   if k==0xff00003c and self.vector_types.get(r[0])=="String":
    seq=self.vectors[r[0]];idx=r[1];item=r[2]&~7
    if r[2]&7!=2 or item not in self.constants.values() or idx>len(seq) or idx>=65536:return 1
    if idx==len(seq):
     if r[0] in self.fixed:return 1
     seq.append(item)
    else:seq[idx]=item
    r[0]=4;return 0
   if k==0xff000048:
    seq=self.arrays.get(r[0])
    if seq is None:return 1
    r[0]=seq[r[1]] if r[1]<len(seq) else 4
    return 0
   if k==0xff000008 and site in (0x478440,0x518dd8):
    seq=self.vectors[r[0]];r[0]=(seq[r[1]]|1) if r[1]<len(seq) else 4;return 0
   if k==0xff000008:r[0]=self.vectors[r[0]][r[1]];return 0
   if k==0x9cd858 and not r[0]:r[0]=16
   return self.bridge.apply(k,r)
  except (Stop,IndexError,KeyError,ValueError,OverflowError,TypeError,MemoryError,struct.error):return 1
 def collect(self,roots):
  # Only at host safe points. Native allocations and ABC metadata are pinned.
  todo=list(roots)+list(self.attached)+[p for p,j in self.closures.values()]+[x for x,_,_ in self.events];live=set()
  for _,cl,fields in self.globals.values():
   for off,t in fields.values():
    if t not in ('uint','int','Boolean','Number'):todo.append(self.u(cl+off)&~7)
  for mapping in self.dictionaries.values():todo.extend(v&~7 for v in mapping.values())
  if hasattr(self,'stagevector'):todo.append(self.stagevector)
  while todo:
   p=todo.pop()
   if p in live or p not in self.obj:continue
   live.add(p);k,sz=self.obj[p]
   if p in self.vectors:
    if self.vector_types.get(p) not in ('Number','uint'):todo.extend(self.vectors[p])
   elif k in self.layouts:
    for off,t in self.layouts[k][1].values():
     if t not in ('uint','int','Boolean','Number'):todo.append(self.u(p+off)&~7)
  for p in set(self.obj)-live:
   k,sz=self.obj.pop(p);self.vectors.pop(p,None);self.vector_types.pop(p,None);self.fixed.discard(p);self.free.append((p,(sz+15)&~15))
  return len(live)
 def resolve(self,p,name,kind=1):
  k=self.obj[p][0]
  hits=[j for j,n,t in self.layouts[k][2].values() if n==name and kind==t]
  if len(hits)>1:
   # Unqualified host resolution prefers the nearest declaration.
   while k in self.types:
    declared=[j for n,t,_,j in self.types[k][0]["methods"] if n==name and kind==t]
    if declared:hits=declared;break
    k=self.types[k][0]["parent"]
  if len(hits)!=1:raise Stop(f'{k}.{name} has {len(hits)} candidates')
  return hits[0]
 def send(self,p,name,*args,kind=1):return self.call(self.resolve(p,name,kind),p,*args)
 def post(self,p,name,*args):self.events.append((p,name,args))
 def pump(self):
  while self.events:
   p,name,args=self.events.popleft();self.send(p,name,*args)
 def call(self,j,p,*args,rest=None):
  if not self.depth:self.diagnostics=[]
  result,params,flags=ix.signatures[j]
  if not ix.addresses[j] or len(params)!=len(args) or flags&1 or self.depth>=20:raise Stop('unsupported signature')
  if bool(flags&4)!=(rest is not None):raise Stop('rest signature')
  argv=[p]
  for t,x in zip(params,args):
   if t=='Number':argv.extend(struct.unpack('<2I',struct.pack('<d',x)))
   else:argv.append(x&0xffffffff)
  if rest is not None:
   values=self.arrays[rest]
   argv.extend([len(values),values[0] if values else 0,rest])
  argv.append(self.env[j]);sp=0xff0000-self.depth*0x10000
  r=(U*16)(*argv[:4]);r[13]=sp;r[14]=0xfff00000
  for i,x in enumerate(argv[4:]):self.put(sp+4*i,x)
  # Bullet.Update (1637) can also trigger a full explosion and its effects.
  d=(C.c_uint64*16)();trace=(U*391)(96000000 if j in (203,1054,1085,1168,1261,1376) else 8000000 if j in (49,185,439,441,1022,1083,1133,1162,1167,1637) else 250000,0,0,0,0,self.traceglobal)
  prev=self.u(self.core+52)
  oldframe=self.u(self.core+180)
  self.depth+=1
  try:code=lib.dispatch(0,ix.addresses[j],r,d,self.buffer,self.callback,trace)
  finally:self.depth-=1
  self.put(self.core+180,oldframe)

  self.last=(j,code,*trace[:5])
  self.history=[list(trace[7+6*(i%64):13+6*(i%64)]) for i in range(max(trace[6]-64,0),trace[6])]
  if code or r[13]!=sp or r[15]!=0xfff00000 or self.u(self.core+52)!=prev:
   self.put(self.core+52,prev)
   self.diagnostics.append(f'{ix.labels[j]} status {code} pc {trace[1]:#x} last_target {trace[3]:#x} memory {trace[4]:#x}')
   raise Stop(' <- '.join(self.diagnostics))
  if result=='void':return None
  if result=='Number':return struct.unpack('<d',struct.pack('<II',r[0],r[1]))[0]
  return r[0]

 def string(self,p):
  if p in self.decoded:return self.decoded[p]
  if p not in self.constants.values():raise ValueError('unknown string')
  start=self.u(p+8);end=start+self.u(p+16)*2
  if end>len(self.m):raise ValueError('string bounds')
  self.decoded[p]=self.m[start:end].decode('utf-16le')
  return self.decoded[p]
 def fire(self,name,event):
  for receiver,mid in tuple(self.listeners.get((self.stage,name),[])):
   self.call(mid,receiver,event)
