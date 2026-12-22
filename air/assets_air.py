"""AIR bindings for original AssetManager methods."""
import heapq,re,struct
import index as ix

class AssetsRuntime:
 def setup_assets(self):
  self.pending_swf=[];self.pending_io=[];self.io_events={};self.read_urls=[];self.loaders={};self.requests={};self.regex={};self.directory_methods={};self.activation={};self.local_functions={};self.runtime_names={}
  self.cancel_global=self.alloc(32);self.cancel_fn=self.alloc(32)
  self.put(self.cancel_global+8,self.alloc(48))
  self.timeouts=[];self.timeout_id=0
  self.timeout_global=self.alloc(32);self.timeout_fn=self.alloc(32)
  self.put(self.timeout_global+8,self.alloc(48))
  self.name_global=self.alloc(32);self.name_fn=self.alloc(32)
  self.put(self.name_global+8,self.alloc(48))
  # AOT pool multiname table has two header words before the index.
  entries=self.alloc(8+4*len(ix.names))
  self.put(self.pool+48,entries)
  for i in range(len(ix.names)):self.put(entries+8+4*i,i)


 def asset_service(self,k,r):
  if k==0x5357bc and r[0] in self.arrays:
   values=self.arrays[r[0]];r[0]=values[r[1]] if r[1]<len(values) else 4;return 0
  if k==0x24ed50 and r[1]&~7 in self.dictionaries and self.obj.get(r[1]&~7,('',))[0]=='Object#host':
   name=self.multinames.get(r[2])
   if not name:return 1
   r[0]=self.dictionaries[r[1]&~7].get(name,4);return 0
  if k==0x51a85c and r[1] in self.local_functions and r[2]==0x10000000:
   if ix.signatures[self.local_functions[r[1]][0]][:2]!=('void',[]):return 1
   self.invoke_local(r[1],r[3]);r[0]=4;return 0
  if k==0x51c598 and not r[1] and r[2]&~7 in self.local_functions:r[0]=r[2]&~7;return 0
  if k==0x353404 and r[0] in self.loaders and r[1] in self.requests:
   url=self.requests[r[1]]
   if 'complete' not in self.loaders[r[0]]:return 1
   base=self.files[self.appdir];path=base/url[5:]
   if path not in self.files.values() or path.is_symlink() or not path.is_file():return 1
   path.resolve(strict=True).relative_to(base)
   self.pending_io.append((r[0],url,path));r[0]=4;return 0
  if k==0x3534a4 and r[0] in self.loaders:
   fn=r[2]
   if fn not in self.local_functions:return 1
   self.loaders[r[0]][self.string(r[1])]=fn;r[0]=4;return 0
  if k==0x244bbc and r[0]==self.external['String'][1] and r[2]&7==2:
   value=self.string(r[1]&~7);sep=self.string(r[2]&~7)
   parts=value.split(sep) if sep else list(value)
   p=self._display('Array');self.arrays[p]=[self.intern(x)|2 for x in parts[:r[3]]]
   r[0]=p;return 0
  if k==0x51fc74 and r[3]&~7 in self.dictionaries:
   value=self.u(r[13])
   if value not in self.arrays:return 1
   self.dictionaries[r[3]&~7][self.string(r[2])]=value|1;r[0]=4;return 0
  if k==0x51b69c and r[1] in (1,4):r[0]=0;return 0
  if k==0x51b69c and r[1]&~7 in self.arrays:r[0]=r[1]&~7;return 0
  if k==0x2316c4 and r[0]==self.builtins and r[1]==8:
   r[0]=self.external['String'][1];return 0
  if k==0x24506c and r[2]&7==2 and r[3]&7==2:
   r[0]=self.intern(self.string(r[1]).replace(self.string(r[2]&~7),self.string(r[3]&~7),1));return 0
  if k==0x24506c and r[2]&~7 in self.regex:
   expr,flags=self.regex[r[2]&~7]
   text=self.string(r[1]&~7);repl=self.string(r[3]&~7)
   r[0]=self.intern(expr.sub(lambda m:repl,text,count=0 if 'g' in flags else 1));return 0
  if k==0x51c78c and r[1]==self.external['RegExp'][1] and r[2] in (0x15000000,0x15500000):
   pattern=self.string(self.u(r[13]));flags=self.string(self.u(r[13]+4)) if r[2]==0x15500000 else ''
   if flags not in ('','g','i','gi','ig','m','gm'):return 1
   try:expr=re.compile(pattern,(re.I if 'i' in flags else 0)|(re.M if 'm' in flags else 0))
   except re.error:return 1
   p=self.alloc(32);self.regex[p]=(expr,flags);r[0]=p|1;return 0
  if k==0x51c598 and r[2]&~7 in self.regex:r[0]=r[2]&~7;return 0
  if k==0x51d2b0 and r[2]&~7 in self.regex and self.multinames.get(r[1])=='exec':
   text=self.string(self.u(r[13]+4)&~7)
   match=self.regex[r[2]&~7][0].search(text)
   if not match:r[0]=1;return 0
   p=self._display('Array')
   self.arrays[p]=[self.intern(x)|2 if x is not None else 4 for x in (match.group(),*match.groups())]
   r[0]=p|1;return 0
  if k==0x51d2b0 and self.multinames.get(r[1])=='toLowerCase' and r[2]&7==2:
   r[0]=self.intern(self.string(r[2]&~7).lower())|2;return 0
  if k==0x51bf64 and r[3] in self.vector_types:
   typ=self.vector_types[r[3]]
   if typ in ('Number','uint'):return 1
   r[0]=self.vectors[r[3]][r[2]]|(2 if typ=='String' else 1);return 0
  if k==0x51c37c:
   if r[0] not in self.env:return 1
   j=self.env.index(r[0])
   if not ix.signatures[j][2]&2:return 1
   p=self.alloc(128);self.put(p+4,0x40000000)
   self.activation[p]=j;r[0]=p;return 0
  if k==0x51d7dc:
   _,scope,j=struct.unpack_from('<3I',self.m,r[13])
   if r[3]>16 or j>=len(ix.addresses) or not ix.addresses[j]:return 1
   captures=struct.unpack_from('<%dI'%r[3],self.m,scope)
   p=self._display('Function');self.local_functions[p]=(j,captures,r[0])
   r[0]=p;return 0
  if k==0x234ffc and r[0]==self.pool:
   if not 0<r[1]<len(ix.names) or not 0xe80000<=r[2]<0xfffff0:return 1
   self.runtime_names[r[2]]=r[1];r[0]=r[2];return 0
  if k==0x2276b0 and r[1] in self.runtime_names:
   key=self.runtime_names.pop(r[1])
   g=self._definition(key)
   if not g:return 1
   r[0]=g;return 0
  if k in (0x24b8b8,0x1cb59c):
   for q,objects in (("flash.net.URLLoader",self.loaders),("flash.utils.ByteArray",self.bytearrays)):
    cls=self.external[q][1]
    if k==0x24b8b8 and r[1]==cls|1:r[0]=cls;return 0
    if k==0x1cb59c and r[1]==cls:r[0]=int(r[0]&7==1 and r[0]&~7 in objects);return 0
  if k==0x24b8b8 and r[1]&~7==self.external['String'][1]:r[0]=r[1]&~7;return 0
  if k==0x1cb59c and r[1]==self.external['String'][1]:r[0]=int(r[0]&7==2 and r[0]>2);return 0
  if k==0x24b8b8 and r[1]&~7 in (self.external['Class'][1],self.external['Array'][1]):
   r[0]=r[1]&~7;return 0
  if k==0x1cb59c and r[1]==self.external['Class'][1]:
   r[0]=int(r[0]&~7 in self.element_types or any(c==r[0]&~7 for g,c in self.external.values()));return 0
  if k==0x1cb59c and r[1]==self.external['Array'][1]:
   r[0]=int(r[0]&~7 in self.arrays);return 0
  if k==0x24ed50 and r[1]&~7==self.cancel_global:
   if self.multinames.get(r[2])!='clearTimeout':return 1
   r[0]=self.cancel_fn|1;return 0
  if k==0x51a85c and r[1]==self.cancel_fn and r[2] in (0x17000000,0x18000000):
   tid=self.u(r[13]);self.timeouts[:]=[t for t in self.timeouts if t[1]!=tid]
   heapq.heapify(self.timeouts);r[0]=4;return 0
  if k==0x24ed50 and r[1]&~7==self.timeout_global:
   if self.multinames.get(r[2])!='setTimeout':return 1
   r[0]=self.timeout_fn|1;return 0
  if k==0x51a85c and r[1] in self.closures and r[2]==0x16000000:
   receiver,j=self.closures[r[1]]
   if ix.signatures[j][:2]!=('void',['Number']):return 1
   self.call(j,receiver,struct.unpack_from('<d',self.m,r[13])[0])
   r[0]=4;return 0
  if k==0x51a85c and r[1]==self.timeout_fn:
   if r[2]!=0x1a700000:return 1
   fn,delay=struct.unpack_from('<2I',self.m,r[13]);fn&=~7
   if fn not in self.local_functions or delay>60000:return 1
   self.timeout_id+=1
   heapq.heappush(self.timeouts,(self.clock_ns()+delay*1000000,self.timeout_id,fn,r[3]))
   r[0]=self.timeout_id<<3|6;return 0
  if k==0x24ed50 and r[1]&~7==self.name_global:
   if self.multinames.get(r[2])!='getQualifiedClassName':return 1
   r[0]=self.name_fn|1;return 0
  if k==0x51a85c and r[1]==self.name_fn:
   value=self.u(r[13])&~7
   if value in self.factories:
    qname=self.types[self.factories[value]][0]["qname"]
    package,sep,cls=qname.rpartition(".")
    r[0]=self.intern(package+"::"+cls if sep else cls)|2;return 0
   if value not in getattr(self,'files',{}):return 1
   r[0]=self.intern('flash.filesystem::File')|2;return 0
  if k==0x51add8 and r[3]&~7 in self.dictionaries:
   r[0]=self.dictionaries[r[3]&~7].get(self.string(r[2]) if r[2] else "null",4);return 0
  if k==0x51add8 and r[3]&~7 in getattr(self,'files',{}):
   path=self.files[r[3]&~7];name=self.string(r[2])
   if name=='getDirectoryListing' and path.is_dir():
    fn=self._display('Function');self.directory_methods[fn]=path;r[0]=fn|1;return 0
   props={'exists':path.exists(),'isDirectory':path.is_dir(),'isHidden':path.name.startswith('.')}
   if name in props:r[0]=13 if props[name] else 5;return 0
   values={'name':path.name,'extension':path.suffix[1:],'url':'app:/'+path.relative_to(self.files[self.appdir]).as_posix()}
   if name not in values:return 1
   r[0]=self.intern(values[name])|2;return 0
  if k==0x51a9d0 and r[1]&~7 in self.local_functions:
   j,captures,env=self.local_functions[r[1]&~7]
   if len(captures)!=2:return 1
   if j==1018 and r[2]==0x1a000000:args=(self.u(r[13]),0)
   elif not ix.signatures[j][1] and r[2]==0x10000000:args=()
   else:return 1
   self.invoke_local(r[1]&~7,r[3],*args)
   r[0]=4;return 0
  if k==0x51a9d0 and r[1]&~7 in self.directory_methods and r[2]==0xa0000000:
   path=self.directory_methods[r[1]&~7]
   entries=[]
   for child in sorted(path.iterdir()):
    if child.is_symlink():continue
    child=child.resolve(strict=True);child.relative_to(self.files[self.appdir])
    p=self._display('flash.filesystem.File')
    self.files[p]=child;entries.append(p|1)
   array=self._display('Array');self.arrays[array]=entries;r[0]=array;return 0
  return 99

 def invoke_local(self,fn,receiver,*args):
   j,captures,env=self.local_functions[fn]
   if len(captures) not in (1,2):raise ValueError('unsupported activation')
   old=self.u(self.env[j]+12)
   scope=self.alloc(64)
   parent=self.u(env+12)
   self.m[scope:scope+32]=self.m[parent:parent+32]
   struct.pack_into(f'<{len(captures)}I',self.m,scope+32,*captures)
   self.put(self.env[j]+12,scope)
   try:return self.call(j,receiver,*args)
   finally:self.put(self.env[j]+12,old)

 def pump_timeout(self):
  if not self.timeouts or self.timeouts[0][0]>self.clock_ns():return False
  _,_,fn,receiver=heapq.heappop(self.timeouts)
  self.invoke_local(fn,receiver)
  return True

 def pump_io(self):
  if not self.pending_io:return False
  loader,url,path=self.pending_io.pop(0)
  if loader in self.image_info:
   raw=self.bytearrays[path]
   if not raw.startswith(bytes.fromhex('89504e470d0a1a0a')):raise ValueError('PNG')
   w,h=struct.unpack_from('>2I',raw,16)
   if not 0<w<=4096 or not 0<h<=4096:raise ValueError('PNG size')
   key=f'png_{path:x}'
   self.images[key]=(w,h,raw)
   bitmap=self._display('flash.display.Bitmap')
   self.bitmaps[bitmap]=dict(key=key,width=w,height=h,scaleX=1.,scaleY=1.,x=0.,y=0.)
   info=self.image_info[loader];info['content']=bitmap
   event=self._display('flash.events.Event');self.io_events[event]=loader
   self.invoke_local(info['complete'],loader,event)
   return True
  path.resolve(strict=True).relative_to(self.files[self.appdir])
  if path.is_symlink() or path.stat().st_size>64*1024*1024:raise ValueError('unsupported file')
  raw=path.read_bytes()
  data=self._display('flash.utils.ByteArray');self.bytearrays[data]=raw
  # URLLoader.onProgress stores counts at 0x353c80 and 0x353dac.
  self.put(loader+40,len(raw));self.put(loader+44,len(raw))
  self.put(loader+48,data|1)
  self.loaders[loader]['data']=data
  self.read_urls.append(url)
  event=self._display('flash.events.Event');self.io_events[event]=loader
  self.invoke_local(self.loaders[loader]['complete'],loader,event)
  return True
