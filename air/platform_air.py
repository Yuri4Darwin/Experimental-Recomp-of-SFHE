"""Platform services for the extracted AOT image, limited to a headless stage."""
from functools import lru_cache
import re,struct,random
import index as ix
@lru_cache(None)
def abc_record(desc):
 p,n,_,tab,c=ix.words(desc,5)
 data=ix.parse(ix.b[p-4096:p-4096+n],c)
 return data['metadata']
def normalized(x):return re.sub('[\ue000-\uf8ff]','',x).lstrip('.')
from save_air import SaveRuntime
from buffers_air import Buffers
class Platform(SaveRuntime,Buffers):
 def _platform(self):
  self.random=random.Random()
  self.formats={};self.text_fields={}
  self.endian={};self.positions={};self.dispatcher_events={};self.event_dispatchers=set();self.open_saves=set();self.local_saves={};self.save_data_by_id={}
  self.sounds={};self.channels={};self.audio=None;self.loader_contexts=set();self.image_loaders={};self.image_info={}
  self.sound_transforms={};self.xml_lists=set();self.xmlattrs={};self.attribute_handles={};self.bytearrays={};self.xmlnodes={};self.scratch_bitmaps={};self.bitmapdata={};self.bitmap_refs={};self.script_globals={};self.priorities={};self.gpu=None;self.context=0;self.context_requests=[];self.context_function=None;self.arrays={};self.parents={};self.dictionaries={};self.weak_keys=set();self.bitmaps={};self.images,self.binary=embedded();self.images=self.images.copy();self.platform_classes={};self.native={};self.hostslots={};self.children={};self.stageprops={}
  self.stageprops.update(color=0,stageWidth=1024,stageHeight=768,frameRate=60.0)
  for desc in self.descriptors:
   for item in abc_record(desc):
    self.platform_classes[normalized(item['qname'])]=(desc,item)
  self.byname={r['qname']:r['name'] for r in ix.metadata if len(self.types[r['name']])==1}
  self.byname.update({r["qname"]:r["qname"] for r in self.types["Tween"]})
  self.buffers={};self.external={};self.props={}
  for q,(desc,r) in self.platform_classes.items():
   if desc==ix.pos+4096:continue
   for name,k,slot,mid in r['static']['methods']:
    env=self.module_env[desc][mid];info=self.u(env+8)
    if not self.u(info+40):
     token=0xfe000000+env
     self.native[token]=(q,name,k);self.put(info+40,token)

  self.start_ns=self.clock_ns()
  self.int_global=self.alloc(32);self.int_function=self.alloc(32)
  self.put(self.int_global+8,self.alloc(48))
  self.parse_global=self.alloc(32);self.parse_function=self.alloc(32)
  self.put(self.parse_global+8,self.alloc(48))
  self.nan_global=self.alloc(32);self.nan_function=self.alloc(32)
  self.put(self.nan_global+8,self.alloc(48))
  self.timer_global=self.alloc(32);self.timer_function=self.alloc(32)
  self.put(self.timer_global+8,self.alloc(48))
  self.definition_global=self.alloc(32);self.definition_function=self.alloc(32)
  self.put(self.definition_global+8,self.alloc(48))
  self.app_class=self.alloc(64);self.put(self.app_class+4,0x40000000)
  self.application=self._display('flash.desktop.NativeApplication')
  self.stage=self._display('flash.display.Stage')
  self.attached={self.stage};self.failures=[]
 def _definition(self,key):
  # Preserve explicit namespaces. Only resolve a unique candidate.
  choices=ix.choices[key] or [ix.qualified[key]]
  if any(normalized(q)=='flash.utils.getTimer' for q in choices):return self.timer_global
  if any(normalized(q)=='flash.utils.getDefinitionByName' for q in choices):return self.definition_global
  if ix.names[key]=="deg2rad":
   if 12 not in self.script_globals:self.script_globals[12]=self.alloc(32)
   return self.script_globals[12]
  if ix.qualified[key]=='starling.utils.getNextPowerOfTwo':
   if 53 not in self.script_globals:self.script_globals[53]=self.alloc(32)
   return self.script_globals[53]
  if ix.names[key]=='getQualifiedClassName':return self.name_global
  if ix.names[key]=='clearTimeout':return self.cancel_global
  if ix.names[key]=='setTimeout':return self.timeout_global
  if ix.names[key]=="isNaN":return self.nan_global
  if ix.names[key]=="parseInt":return self.int_global
  if ix.names[key]=='parseFloat':return self.parse_global
  if ix.names[key]=="trace"   :return self.traceglobal
  hits={normalized(q) for q in choices if normalized(q) in self.platform_classes}
  if len(hits)!=1:return 0
  q=hits.pop()
  if q=="CharLocation" and q in self.globals:
   g,cl,_=self.globals[q];self.put(g+20,cl);return g
  if q in self.byname:return self.globals[self.byname[q]][0]
  if q not in self.external:
   g=self.alloc(80);cl=self.alloc(256)
   self.put(g+{'flash.utils.ByteArray':28,'Object':68,'Class':72,'Function':76,'Number':92,'uint':100,'String':104,'Array':108,'__AS3__.vec.Vector':116}.get(q,16),cl);self.put(cl+4,0x40000000)
   if q=='flash.system.LoaderContext':
    vt=self.alloc(32);traits=self.alloc(32)
    self.put(cl+8,vt);self.put(vt+16,traits);self.put(traits+24,0xff000014)
   self.external[q]=(g,cl)
  return self.external[q][0]
 def _dispatch_table(self,q):
  if q in self.hostslots:return self.hostslots[q]
  if q not in self.platform_classes:return {}
  desc,r=self.platform_classes[q]
  entries=self._dispatch_table(normalized(r['qparent'])).copy()
  for name,k,slot,mid in r['methods']:
   if not slot or k not in (1,2,3):continue
   env=self.module_env[desc][mid];info=self.u(env+8)
   token=0xfe000000+env
   self.native[token]=(q,name,k);self.put(info+40,token)
   entries[slot]=env
  self.hostslots[q]=entries
  return entries
 def _display(self,q):
  entries=self._dispatch_table(q)
  if not hasattr(self,"host_types"):self.host_types={}
  # Only native objects with immutable dispatch tables share them.
  if not hasattr(self,"shared_vt"):self.shared_vt={}
  vt=self.shared_vt.get(q)
  if not vt:
   vt=self.alloc(36+4*max(entries,default=0))
   for slot,env in entries.items():self.put(vt+32+4*slot,env)
   if q in ("Array","Date","flash.geom.Point","flash.geom.Rectangle","flash.geom.Matrix","flash.media.SoundTransform","flash.media.SoundChannel"):self.shared_vt[q]=vt
  p=self.alloc(32 if q=="Date" else 64 if q in ("Array","flash.geom.Point","flash.geom.Rectangle") else 256)
  self.put(p+8,vt);self.put(p+4,0x40000000)
  if q=='Array':
   # Inline indexed reads in translated code use the native slot at +72.
   if not hasattr(self,'array_native'):
    self.array_native=self.alloc(80)
    self.put(self.array_native+72,0xff000048)
   self.put(p,self.array_native)
  if q=='flash.utils.ByteArray':
   if not hasattr(self,'byte_native'):
    self.byte_native=self.alloc(80);self.put(self.byte_native+72,0xff000030)
    self.byte_traits=self.alloc(32);self.put(self.byte_traits+4,self.core)
   self.put(p,self.byte_native);self.put(vt+20,self.byte_traits)
  self.host_types[p]=q
  self.children[p]=[];return p
 def platform_parent(self,k):
  parent=normalized(self.types[k][0]['qparent'])
  while parent in self.byname:
   parent=normalized(self.types[self.byname[parent]][0]['qparent'])
  return parent
 def _base(self,k,vt):
  parent=self.platform_parent(k)
  if parent.startswith('flash.'):
   for slot,env in self._dispatch_table(parent).items():self.put(vt+32+slot*4,env)
  return vt
 def _scope(self):
  self.top=self.alloc(128);self.builtins=self.alloc(128);self.put(self.top+32,self.builtins);self.supers={}
  for row in ix.metadata:
   short=self.byname.get(row['qname'],row['name'])
   if short not in self.globals:continue
   g,cl,_=self.globals[short]
   scope=self.alloc(128);vt=self.alloc(32);base=self.alloc(32);init=self.alloc(24);info=self.alloc(24)
   self.put(scope+4,vt);self.put(vt+4,self.top);self.put(vt+12,base);self.put(base+8,init);self.put(init+8,info)
   parent=normalized(row['qparent']);depth=0
   while parent and parent in self.platform_classes:
    depth+=1
    if depth>22:raise ValueError('scope depth')
    parent=normalized(self.platform_classes[parent][1]['qparent'])
   self.put(scope+20,g|1);self.put(scope+24+4*depth,cl|1)
   if row['qparent']=='Object':self.put(info+8,0xff00001c)
   if row['qparent']=='flash.events.EventDispatcher':self.put(info+8,0xff00002c)
   if row['qparent'] in self.byname:
    parent=self.byname[row['qparent']]
    self.supers[init]=self.types[parent][0]['ctor'];self.put(info+8,0xff000018)
   if row['qparent']=='flash.display.Sprite':self.put(info+8,0xff000010)
   if row["qparent"]=="flash.geom.Rectangle":self.put(info+8,0xff000044)
   for mid in [row['ctor'],row['cctor']]+[x[3] for x in row['methods']+row['static']['methods']]:
    self.put(self.env[mid]+12,scope)
 def _platform_call(self,site,k,r):
  if k==0xff000010:
   obj=self.u(r[2])&~7
   if self.obj.get(obj,('',))[0]!='Root' or r[1]!=0:return 1
   if hasattr(self,'owner') and self.owner!=obj:return 1
   self.owner=obj;self.attached.add(obj);self.children[obj]=[];r[0]=4;return 0
  owner,name,kind=self.native[k];obj=r[0]
  if owner=="flash.geom.Rectangle" and kind==2 and name in ("right","bottom","left","top"):
   x,y,w,h=struct.unpack_from("<4d",self.m,obj+16)
   value={"right":x+w,"bottom":y+h,"left":x,"top":y}[name]
   r[0],r[1]=struct.unpack("<II",struct.pack("<d",value));return 0
  if obj in self.dates and name in ("time","valueOf","getTime","milliseconds","getMilliseconds"):
   value=self.dates[obj]%(1000 if name in ("milliseconds","getMilliseconds") else 2**53)
   r[0],r[1]=struct.unpack("<II",struct.pack("<d",value));return 0
  if obj in self.formats and name=='kerning' and kind==3:
   self.formats[obj][name]=r[1]==13;r[0]=4;return 0
  if obj in self.text_fields:
   field=self.text_fields[obj]
   if kind==3:
    if name in ('width','height','x','y'):value=struct.unpack('<d',struct.pack('<2I',*r[1:3]))[0]
    elif name in ('text','antiAliasType','autoSize'):value=self.string(r[1]) if r[1] else ''
    elif name in ('embedFonts','multiline','wordWrap','defaultTextFormat','selectable','filters'):value=r[1]
    else:return 1
    field[name]=value;field.pop('rendered',None)
    r[0]=4;return 0
   if kind==2 and name in ("textWidth","textHeight"):
    from text_air import layout
    size=layout(field,self.formats[field["defaultTextFormat"]])
    r[0],r[1]=struct.unpack("<II",struct.pack("<d",size[int(name=="textHeight")]));return 0
   if kind==2 and name in ('width','height'):
    r[0],r[1]=struct.unpack('<II',struct.pack('<d',field[name]));return 0
  if owner=="Math" and name in ("min","max") and kind==1:
   if self.u(r[13]+4):return 1
   x,y=struct.unpack("<dd",struct.pack("<4I",r[1],r[2],r[3],self.u(r[13])))
   result=(min if name=="min" else max)(x,y) if x==x and y==y else float("nan")
   r[0],r[1]=struct.unpack("<II",struct.pack("<d",result));return 0
  if (owner,name,kind)==("Math","random",1):
   r[0],r[1]=struct.unpack("<2I",struct.pack("<d",self.random.random()));return 0
  obj=r[0]
  if (owner,name,kind)==('flash.net.SharedObject','getLocal',1):
   key=(self.string(r[1]),self.string(r[2]),bool(r[3]))
   if key not in self.local_saves:
    shared=self._display(owner);data=self.read_save(key)
    self.save_data_by_id[shared]=data;self.local_saves[key]=shared
   r[0]=self.local_saves[key];self.open_saves.add(r[0]);return 0
  if obj in self.save_data_by_id and name=='data' and kind==2:
   r[0]=self.save_data_by_id[obj]|1;return 0
  if (owner,name,kind)==("flash.system.ApplicationDomain","currentDomain",2):
   if not hasattr(self,"domain"):self.domain=self._display(owner)
   r[0]=self.domain;return 0
  if obj in self.xml_lists and name=="length" and kind==1:
   r[0]=len(self.arrays[obj]);return 0
  if name=='elements' and kind==1 and (obj in self.xmlnodes or obj in self.xml_lists):
   tag=self.string(r[1]&~7)
   nodes=[self.xmlnodes[obj]] if obj in self.xmlnodes else [self.xmlnodes[x&~7] for x in self.arrays[obj]]
   p=self._display('XMLList');self.xml_lists.add(p);self.arrays[p]=[]
   for node in nodes:
    for child in node:
     if tag!='*' and tag!=child.tag:continue
     x=self._display('XML');self.xmlnodes[x]=child;self.arrays[p].append(x|1)
   r[0]=p;return 0
  if obj in self.bitmapdata and name=='dispose' and kind==1:
   del self.bitmapdata[obj];self.scratch_bitmaps.pop(obj,None);r[0]=4;return 0
  if obj in self.xmlnodes and name=="localName" and kind==1:
   r[0]=self.intern(self.xmlnodes[obj].tag.rsplit("}",1)[-1])|2;return 0
  if obj in self.image_loaders and name=='name':
   if kind==3:self.props[obj,name]=r[1];r[0]=4;return 0
   if kind==2:r[0]=self.props.get((obj,name),0);return 0
  if obj in self.image_loaders and name=='contentLoaderInfo' and kind==2:
   r[0]=self.image_loaders[obj];return 0
  if obj in self.image_info and name=='addEventListener' and (r[2] in self.local_functions or r[2] in self.closures):
   self.image_info[obj][self.string(r[1])]=r[2];r[0]=4;return 0
  if owner=="String" and name=="length" and kind==2 and obj in self.constants.values():
   r[0]=self.u(obj+16);return 0
  if obj in self.bytearrays and owner=='flash.utils.ByteArray':
   raw=self.bytearrays[obj];pos=self.positions.get(obj,0)
   if name=='endian':
    if kind==2:r[0]=self.intern(self.endian.get(obj,'big')+'Endian');return 0
    order=self.string(r[1])
    if order not in ('bigEndian','littleEndian'):return 1
    self.endian[obj]=order[:-6];r[0]=4;return 0
   if name in ('writeByte','writeShort','writeInt','writeUnsignedInt'):
    size={'writeByte':1,'writeShort':2}.get(name,4)
    if pos+size>67108864:return 1
    data=(r[1] & ((1<<(8*size))-1)).to_bytes(size,self.endian.get(obj,'big'))
    self.bytearrays[obj]=raw[:pos]+data+raw[pos+size:]
    self.positions[obj]=pos+size;r[0]=4;return 0
   if name=="readUTFBytes" and pos+r[1]<=len(raw):
    end=pos+r[1];r[0]=self.intern(raw[pos:end].decode("utf-8-sig"));self.positions[obj]=end;return 0
   if name=="length" and kind==3 and r[1]<=67108864:
    self.bytearrays[obj]=raw[:r[1]].ljust(r[1],b"\0");self.positions[obj]=min(pos,r[1]);r[0]=4;return 0
   if name=="_uncompress" and self.string(r[1])=="zlib":
    import zlib
    stream=zlib.decompressobj()
    try:out=stream.decompress(raw,67108865)
    except zlib.error:return 1
    if not stream.eof or len(out)>67108864:return 1
    self.bytearrays[obj]=out;self.positions[obj]=0;r[0]=4;return 0
   if name=="writeBytes" and r[1] in self.bytearrays:
    src=self.bytearrays[r[1]];start=r[2];end=start+r[3] if r[3] else len(src)
    if not start<=end<=len(src) or pos+end-start>67108864:return 1
    part=src[start:end];self.bytearrays[obj]=raw[:pos]+part+raw[pos+len(part):]
    self.positions[obj]=pos+len(part);r[0]=4;return 0
   if name=='position':
    if kind==2:r[0]=pos;return 0
    if kind==3 and r[1]<=len(raw):self.positions[obj]=r[1];r[0]=4;return 0
   if name=='bytesAvailable':r[0]=len(raw)-pos;return 0
   if name in ('readInt','readUnsignedInt') and pos+4<=len(raw):
    r[0]=int.from_bytes(raw[pos:pos+4],self.endian.get(obj,'big'));self.positions[obj]=pos+4;return 0
  if obj in self.bytearrays and (owner,name,kind)==("flash.utils.ByteArray","length",2):
   r[0]=len(self.bytearrays[obj]);return 0
  if obj in self.sounds and (owner,name,kind)==("flash.media.Sound","play",1):
   offset=struct.unpack('<d',struct.pack('<2I',*r[1:3]))[0]
   transform=self.u(r[13])
   channel=self._display("flash.media.SoundChannel")
   mix=self.sound_transforms.get(transform,dict(volume=1.,pan=0.)).copy()
   self.channels[channel]=mix
   if self.audio:self.audio.play(channel,self.sounds[obj],offset,r[3],mix)
   r[0]=channel;return 0
  if obj in self.channels and owner=="flash.media.SoundChannel":
   if name=="stop":
    if self.audio:self.audio.stop(obj)
    r[0]=4;return 0
   if name=="soundTransform":
    if kind==2:
     p=self._display("flash.media.SoundTransform");self.sound_transforms[p]=self.channels[obj].copy();r[0]=p;return 0
    if kind==3:
     self.channels[obj]=self.sound_transforms[r[1]].copy()
     if self.audio:self.audio.mix(obj,self.channels[obj])
     r[0]=4;return 0
  if obj in self.sounds and (owner,name,kind)==("flash.media.Sound","loadCompressedDataFromByteArray",1):
   raw=self.bytearrays.get(r[1])
   if not raw or not 0<r[2]<=len(raw):return 1
   self.sounds[obj]=raw[:r[2]];r[0]=4;return 0
  if (owner,name,kind)==("flash.events.Event","target",2) and obj in self.io_events:
   r[0]=self.io_events[obj]|1;return 0
  if (owner,name,kind)==('__AS3__.vec.Vector$object','length',2) and obj in self.vectors:
   r[0]=len(self.vectors[obj]);return 0
  if (owner,name,kind)==("Array","length",3) and obj in self.arrays:
   n=r[1];items=self.arrays[obj]
   if n>65536:return 1
   del items[n:];items.extend([4]*(n-len(items)));r[0]=4;return 0
  if (owner,name,kind)==('Array','length',2) and obj in self.arrays:
   r[0]=len(self.arrays[obj]);return 0
  if obj in self.sound_transforms and name in ('volume','pan'):
   if kind==2:r[0],r[1]=struct.unpack('<2I',struct.pack('<d',self.sound_transforms[obj][name]));return 0
   if kind==3:self.sound_transforms[obj][name]=struct.unpack('<d',struct.pack('<2I',r[1],r[2]))[0];r[0]=4;return 0
  if (owner,name)==('Array','pop') and obj in self.arrays:
   r[0]=self.arrays[obj].pop() if self.arrays[obj] else 4;return 0
  if (owner,name)==('Array','push') and obj in self.arrays:
   items=self.arrays.get(r[3])
   if items is None or len(items)!=r[1] or len(self.arrays[obj])+len(items)>65536:return 1
   self.arrays[obj].extend(items);r[0]=len(self.arrays[obj]);return 0
  if (owner,name)==("__AS3__.vec.Vector$uint","push") and self.vector_types.get(obj)=="uint":
   items=self.arrays.get(r[3],[])
   if obj in self.fixed or len(items)!=r[1] or any(v&7 not in (6,7) for v in items):return 1
   values=[(struct.unpack("<i",struct.pack("<I",v))[0]>>3 if v&7==6 else int(struct.unpack_from("<d",self.m,v&~7)[0]))&0xffffffff for v in items]
   start=len(self.vectors[obj]);data=self.numeric_resize(obj,start+len(values))
   for i,item in enumerate(values):data[start+i]=item
   r[0]=len(data);return 0
  if (owner,name)==('__AS3__.vec.Vector$double','push') and self.vector_types.get(obj)=='Number':
   items=self.arrays.get(r[3],[])
   if obj in self.fixed or len(items)!=r[1] or any(v&7!=6 for v in items):return 1
   if len(self.vectors[obj])+len(items)>65536:return 1
   start=len(self.vectors[obj]);data=self.numeric_resize(obj,start+len(items))
   for i,item in enumerate(items):data[start+i]=float(item>>3)
   r[0]=len(data);return 0
  if (owner,name)==('__AS3__.vec.Vector$object','pop') and obj in self.vector_types:
   if obj in self.fixed or self.vector_types[obj] in ('uint','Number'):return 1
   r[0]=(self.vectors[obj].pop()|1) if self.vectors[obj] else 4
   return 0
  if (owner,name)==('__AS3__.vec.Vector$object','push') and obj in self.vector_types:
   if obj in self.fixed or r[3] not in self.arrays:return 1
   items=self.arrays[r[3]]
   if len(items)!=r[1] or len(self.vectors[obj])+len(items)>65536:return 1
   for atom in items:
    if atom&7==1 and atom&~7 in self.vector_types and self.vector_types[obj]=="Vector.<"+self.vector_types[atom&~7]+">":continue
    if atom&7==1 and self.host_types.get(atom&~7)==self.vector_types[obj]:continue
    if self.vector_types[obj]=='String' and atom&7==2 and atom&~7 in self.constants.values():continue
    if self.vector_types[obj]=="XML" and atom&7==1 and atom&~7 in self.xmlnodes:continue
    if self.vector_types[obj]=='Function' and atom&7==1 and atom&~7 in self.closures:continue
    actual=self.obj.get(atom&~7,('',))[0]
    while actual in self.layouts and actual!=self.vector_types[obj]:
     actual=self.types[actual][0]['parent']
    if actual!=self.vector_types[obj]:return 1
   self.vectors[obj].extend(atom&~7 for atom in items)
   r[0]=len(self.vectors[obj]);return 0
  if (owner,name) in [('flash.ui.Multitouch','inputMode'),('flash.media.SoundMixer','audioPlaybackMode')]:
   if kind==3:self.props[owner,name]=r[1];r[0]=4;return 0
   if kind==2 and (owner,name) in self.props:r[0]=self.props[owner,name];return 0
  if obj==getattr(self,'stage3d',None) and (owner,name,kind)==('flash.display.Stage3D','context3D',2):
   r[0]=self.context;return 0
  if owner=='flash.display.Stage3D' and obj==getattr(self,'stage3d',None) and name in ('x','y'):
   if kind==3:self.props[obj,name]=(r[1],r[2]);r[0]=4;return 0
   if kind==2:r[0],r[1]=self.props.get((obj,name),(0,0));return 0
  # The AOT mip loop clears and redraws a top-left region, then uploads it.
  # Defer rasterization until that upload, validating the exact transform.
  if obj in self.xmlnodes and (owner,name)==('XML','attribute'):
   attr=self.string(r[1]&~7)
   value=self.xmlnodes[obj].get(attr,'')
   if value not in self.attribute_handles:
    handle=self.alloc(32);self.xmlattrs[handle]=value;self.attribute_handles[value]=handle
   r[0]=self.attribute_handles[value];return 0
  if obj in self.scratch_bitmaps and owner=='flash.display.BitmapData':
   surface=self.scratch_bitmaps[obj]
   if name in ("width","height") and kind==2:r[0]=surface["size"][int(name=="height")];return 0
   if name=="draw" and r[1] in self.text_fields and not r[3]:
    from text_air import layout
    field=self.text_fields[r[1]];w,h=surface["size"]
    sx,b,c,sy,dx,dy=struct.unpack_from("<6d",self.m,r[2]+16)
    if (sx,b,c,sy)!=(1,0,0,1):return 1
    raw=layout(field,self.formats[field["defaultTextFormat"]],w,h,dx,dy)
    key=f"text_{obj:x}";self.images[key]=(w,h,raw);self.bitmapdata[obj]=key
    r[0]=4;return 0
   if name=="rect" and kind==2:r[0]=self.rect(0,0,*surface["size"]);return 0
   if name=='copyPixels' and r[1] in self.bitmapdata:
    if r[3]!=self.static('Texture','sOrigin') or struct.unpack_from('<2d',self.m,r[3]+16)!=(0.,0.):return 1
    if any(struct.unpack_from('<3I',self.m,r[13])):return 1
    key=self.bitmapdata[r[1]]
    w,h,src=self.images[key]
    W,H=surface['size']
    if w>W or h>H or struct.unpack_from('<4d',self.m,r[2]+16)!=(0,0,w,h):return 1
    padded=f'{key}$pad{W}x{H}'
    self.images[padded]=(W,H,src)
    self.bitmapdata[obj]=padded
   elif name=='fillRect' and not r[2]:
    x,y,w,h=struct.unpack_from('<4d',self.m,r[1]+16)
    if x or y or not (0<w<=surface['size'][0] and 0<h<=surface['size'][1]):return 1
    surface.pop('source',None);surface['region']=(w,h)
   elif name=='draw' and r[1] in self.bitmapdata and not r[3]:
    if struct.unpack_from('<3I',self.m,r[13])!=(0,0,1):return 1
    key=self.bitmapdata[r[1]];w,h,_=self.images[key]
    sx,b,c,sy,tx,ty=struct.unpack_from('<6d',self.m,r[2]+16)
    if b or c or tx or ty or surface.get('region')!=(w*sx,h*sy):return 1
    surface['source']=key
   elif name=='dispose':
    self.bitmapdata.pop(obj,None);del self.scratch_bitmaps[obj]
   else:return 1
   r[0]=4;return 0
  if obj in self.bitmaps and name=='bitmapData' and kind==2:
   if obj not in self.bitmap_refs:
    data=self._display('flash.display.BitmapData')
    self.bitmap_refs[obj]=data;self.bitmapdata[data]=self.bitmaps[obj]['key']
   r[0]=self.bitmap_refs[obj];return 0
  if obj in self.bitmapdata and name=="rect" and kind==2:r[0]=self.rect(0,0,*self.images[self.bitmapdata[obj]][:2]);return 0
  if obj in self.bitmapdata and name in ('width','height') and kind==2:
   r[0]=self.images[self.bitmapdata[obj]][int(name=='height')];return 0
  if self.gpu and owner=="flash.display3D.textures.TextureBase" and name=="dispose":
   self.gpu.release_texture(obj);r[0]=4;return 0
  if self.gpu and owner=='flash.display3D.textures.Texture' and name=='uploadFromBitmapData':
   if self.gpu.upload(self,obj,r[1],r[2]):r[0]=4;return 0
  if name=="dispose" and owner in ("flash.display3D.VertexBuffer3D","flash.display3D.IndexBuffer3D") and self.host_types.get(obj)==owner:
   self.buffers.pop(obj,None);r[0]=4;return 0
  if self.gpu and (obj==self.context or obj in self.buffers):
   result=self.buffer_service(owner,name,obj,r)
   if result is not None:return result
  if obj in self.matrices3d and name=='copyRawDataFrom':
   data=self.vectors[r[1]][r[2]:r[2]+16]
   if len(data)!=16:return 1
   self.matrices3d[obj]=[data[(i%4)*4+i//4] if r[3] else data[i] for i in range(16)]
   r[0]=4;return 0
  if obj in self.programs and owner=='flash.display3D.Program3D' and name=='upload':
   # Retain original bytecode. A Metal pipeline is built separately at draw time.
   pair=tuple(self.bytearrays.get(arg,b'') for arg in r[1:3])
   for stage,code in enumerate(pair):
    if len(code)<31 or (len(code)-7)%24 or code[:7]!=bytes((160,1,0,0,0,161,stage)):return 1
   self.programs[obj]=pair;r[0]=4;return 0
  if self.gpu and obj==self.context and owner=='flash.display3D.Context3D':
   if name=='createProgram':
    p=self._display('flash.display3D.Program3D');self.programs[p]=None;r[0]=p;return 0
   if self.gpu.invoke(self,name,kind,r):return 0
  if obj in self.closures and (owner,name,kind)==('Function','apply',1):
   receiver,j=self.closures[obj]
   if ix.labels[j]!='AssetManager.enqueue' or r[2] not in self.arrays:return 1
   self.call(j,receiver,rest=r[2]);r[0]=4;return 0
  if obj in self.closures and (owner,name,kind)==('Function','length',2):
   r[0]=len(ix.signatures[self.closures[obj][1]][1]);return 0
  if obj==self.context_function and (owner,name,kind)==('Function','length',2):
   r[0]=2;return 0
  if (owner,name,kind)==('flash.ui.Mouse','supportsCursor',2):r[0]=0;return 0
  if owner=='flash.system.Capabilities' and kind==2:
   if name=='isDebugger':r[0]=0;return 0
   text={'version':'MAC 0,1,0,0','manufacturer':'Apple Macintosh','os':'Mac OS','cpuArchitecture':'ARM64'}.get(name)
   if text:
    r[0]=self.intern(text);return 0
   if name in ('screenResolutionX','screenResolutionY','screenDPI'):
    n=132 if name=='screenDPI' else self.stageprops['stageWidth' if name.endswith('X') else 'stageHeight']
    r[0],r[1]=struct.unpack('<II',struct.pack('<d',n));return 0
  if name=='requireOwnerPermissions':
   if obj!=self.stage or getattr(self,'owner',0) not in self.attached:return 1
   r[0]=4;return 0
  if obj in self.loaders and (owner,name,kind)==("flash.events.EventDispatcher","removeEventListener",1):
   if r[2] not in self.local_functions:return 1
   event=self.string(r[1])
   if not r[3] and self.loaders[obj].get(event)==r[2]:del self.loaders[obj][event]
   r[0]=4;return 0
  if obj in self.event_dispatchers and name=="hasEventListener":
   r[0]=int(bool(self.dispatcher_events.get(obj,{}).get(self.string(r[1]))));return 0
  if obj in self.event_dispatchers and name in ('addEventListener','removeEventListener'):
   if r[2] not in self.local_functions and r[2] not in self.closures:return 1
   event=self.string(r[1]);listeners=self.dispatcher_events.setdefault(obj,{}).setdefault(event,[])
   if name=='addEventListener' and r[2] not in listeners:listeners.append(r[2])
   if name=='removeEventListener' and r[2] in listeners:listeners.remove(r[2])
   r[0]=4;return 0
  if name in ('addEventListener','removeEventListener'):
   if obj not in (self.stage,getattr(self,'stage3d',None)) or r[2] not in self.closures:return 1
   receiver,mid=self.closures[r[2]]
   if receiver not in self.obj:return 1
   key=(obj,self.string(r[1]));listeners=self.listeners.setdefault(key,[])
   if name=='removeEventListener':
    if (receiver,mid) in listeners:listeners.remove((receiver,mid))
   elif (receiver,mid) not in listeners:
    self.priorities[key,receiver,mid]=struct.unpack_from('<i',self.m,r[13])[0]
    listeners.append((receiver,mid))
    listeners.sort(key=lambda pair:-self.priorities[key,pair[0],pair[1]])
   r[0]=4;return 0
  if owner=="flash.display.DisplayObject" and obj in self.children and obj not in self.bitmaps and name in ("scaleX","scaleY","x","y"):
   if kind==3:self.props[obj,name]=(r[1],r[2]);r[0]=4;return 0
   if kind==2:r[0],r[1]=self.props.get((obj,name),(0,0x3ff00000 if name.startswith("scale") else 0));return 0
  if obj in self.bitmaps and name in ('width','height','scaleX','scaleY','x','y'):
   props=self.bitmaps[obj]
   if kind==3:
    props[name]=struct.unpack('<d',struct.pack('<2I',r[1],r[2]))[0]
    r[0]=4;return 0
   if kind==2:
    value=props.get(name,0.)
    if name in ('width','height'):value*=abs(props['scaleX' if name=='width' else 'scaleY'])
    r[0],r[1]=struct.unpack('<II',struct.pack('<d',value));return 0
  if name=='stage' and kind==2:
   r[0]=self.stage if obj in self.attached else 0;return 0
  if name=='removeChild' and obj in self.children and kind==1:
   child=r[1]
   if self.parents.get(child)!=obj:return 1
   self.children[obj].remove(child);del self.parents[child]
   todo=[child]
   while todo:
    node=todo.pop();todo.extend(self.children.get(node,[]));self.attached.discard(node)
   r[0]=child;return 0
  if name=='addChild' and obj in self.children and r[1] in self.children:
   child=r[1];ancestor=obj
   if child==self.stage:return 1
   while ancestor:
    if ancestor==child:return 1
    ancestor=self.parents.get(ancestor)
   if child in self.parents:self.children[self.parents[child]].remove(child)
   self.parents[child]=obj;self.children[obj].append(child)
   todo=[child]
   while todo:
    node=todo.pop();todo.extend(self.children.get(node,[]))
    if obj in self.attached:self.attached.add(node)
    else:self.attached.discard(node)
   r[0]=r[1];return 0
  if owner=='flash.display.Stage' and obj==self.stage and name=='stage3Ds' and kind==2:
   if not hasattr(self,'stagevector'):
    self.stage3d=self._display('flash.display.Stage3D');self.stagevector=self.vector([self.stage3d])
   r[0]=self.stagevector;return 0
  if obj==self.stage and name in ('color','scaleMode','align','frameRate','stageWidth','stageHeight'):
   if kind==3:
    self.stageprops[name]=struct.unpack('<d',struct.pack('<II',r[1],r[2]))[0] if name=='frameRate' else r[1]
    r[0]=4;return 0
   if kind==2 and name in self.stageprops:
    if name=='frameRate':r[0],r[1]=struct.unpack('<II',struct.pack('<d',self.stageprops[name]))
    else:r[0]=self.stageprops[name]
    return 0
  self.failures.append((site,owner,name,kind));return 1

 def intern(self,text):
  if text not in self.constants:
   raw=text.encode('utf-16le')
   p=self.alloc(26+len(raw));self.put(p+4,0x40000000);self.put(p+8,p+24);self.put(p+16,len(raw)//2);self.put(p+20,1)
   self.m[p+24:p+24+len(raw)]=raw;self.constants[text]=p
  return self.constants[text]

 def bitmap_call(self,k,r):
  if k==0x51c300:
   attr=self.multinames.get(r[1])
   for name,(g,cl,fields) in self.globals.items():
    if cl==r[2] and attr in fields and fields[attr][1]=='Class':
     cls=self.static(name,attr)
     if self.factories.get(cls) in self.binary:
      p=self._display('flash.utils.ByteArray');self.bytearrays[p]=self.binary[self.factories[cls]]
      r[0]=p|1;return 0
     for key,(width,height,raw) in self.images.items():
      if key in self.globals and self.globals[key][1]==cls:
       p=self._display('flash.display.Bitmap')
       self.bitmaps[p]=dict(key=key,width=width,height=height,scaleX=1.,scaleY=1.,x=0.,y=0.)
       r[0]=p|1;return 0
  elif k==0x24b8b8 and r[1]&~7==self.external['flash.display.Bitmap'][1]:
   r[0]=r[1]&~7;return 0
  elif k==0x1cb59c and r[0]&~7 in self.bitmaps and r[1]==self.external['flash.display.Bitmap'][1]:
   r[0]=1;return 0
  return 99

@lru_cache(None)
def embedded():
 b=ix.swf;i=8+((5+4*(b[8]>>3)+7)//8)+4
 assets={};symbols={};binary={}
 while i<len(b):
  h=struct.unpack_from('<H',b,i)[0];i+=2;n=h&63
  if n==63:n=struct.unpack_from('<I',b,i)[0];i+=4
  if h>>6==87:
   binary[struct.unpack_from('<H',b,i)[0]]=b[i+6:i+n]
  if h>>6==21:
   raw=b[i+2:i+n];assert raw.startswith(bytes.fromhex('89504e470d0a1a0a'))
   assets[struct.unpack_from('<H',b,i)[0]]=(*struct.unpack_from('>2I',raw,16),raw)
  if h>>6==76:
   pos=i+2
   for _ in range(struct.unpack_from('<H',b,i)[0]):
    tag=struct.unpack_from('<H',b,pos)[0];pos+=2
    end=b.index(0,pos,i+n);symbols[tag]=b[pos:end].decode();pos=end+1
  i+=n
 return {symbols[t]:v for t,v in assets.items()},{symbols[t]:v for t,v in binary.items() if t in symbols}
