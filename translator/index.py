from pathlib import Path
import struct,hashlib,zipfile,collections
out=Path('analysis/recomp')
app=Path('extraction/Payload/Extraction HD.app')
b=(app/'Extraction HD').read_bytes()
assert hashlib.sha256(b).hexdigest()=='2c5280f0a694ffa1b966695a3696cb5568ba2ada346f862ab711a207756a22cc'
def words(va,n):return struct.unpack_from('<%dI'%n,b,va-4096)
swf=(app/'Root.swf').read_bytes()
key=swf.split(b'merged\0\0\0\0\0',1)[1][:20]
assert b.count(key)==1
pos=b.index(key)+20
base,size,_,table,count=struct.unpack_from('<5I',b,pos)
abc=b[base-4096:base-4096+size]
assert abc[:4]==bytes.fromhex('10002e00')
addresses=words(table,count)
def parse(abc,count,root=False):
 i=4
 def byte():
  nonlocal i
  i+=1
  return abc[i-1]
 def u():
  v=0
  for shift in range(0,35,7):
   x=byte();v|=(x&127)<<shift
   if x<128 or shift==28:return v&0xffffffff
  raise ValueError
 def skip(n):
  nonlocal i
  i+=n
 def many(n):
  for _ in range(n):u()
 def pool():return range(1,u())
 for _ in range(2):
  for j in pool():u()
 skip(8*max(0,u()-1))
 strings=['']
 for j in pool():
  n=u();strings.append(abc[i:i+n].decode('utf8','replace'));skip(n)
 namespaces=[""]
 for j in pool():byte();namespaces.append(strings[u()])
 sets=[[]]
 for j in pool():sets.append([namespaces[u()] for _ in range(u())])
 choices=[[]]
 names=[''];qualified=['']
 for j in pool():
  k=byte();s='';ns='';opts=[]
  if k in (7,13):ns=namespaces[u()];s=strings[u()]
  elif k in (15,16):s=strings[u()]
  elif k in (17,18):pass
  elif k in (9,14):s=strings[u()];opts=sets[u()]
  elif k in (27,28):u()
  elif k==29:u();many(u())
  else:raise ValueError(k)
  choices.append([(x+'.' if x else '')+s for x in opts]);names.append(s);qualified.append(ns+"."+s if ns else s)
 methods=u();assert methods==count
 labels=['']*count; signatures=[]
 for j in range(count):
  n=u();result=names[u()];params=[names[u()] for _ in range(n)];u();flags=byte();signatures.append((result,params,flags))
  if flags&8:
   for _ in range(u()):u();byte()
  if flags&128:many(n)
 for j in range(u()):u();many(2*u())
 metadata=[]
 def traits(owner,record=None):
  for _ in range(u()):
   name=names[u()];f=byte();k=f&15;slot=u()
   if k in (0,6):
    ty=names[u()]
    if record is not None:record['fields'].append((name,ty,slot))
    if u():byte()
   elif k in (1,2,3,5):
    mid=u();labels[mid]=owner+'.'+name
    if record is not None:record['methods'].append((name,k,slot,mid))
   elif k==4:u()
   else:raise ValueError(k)
   if f&64:many(u())
 classes=[];interfaces=[]
 for j in range(u()):
  ni=u();name=names[ni];classes.append(name);pi=u();parent=names[pi]
  record=dict(name=name,qname=qualified[ni],qparent=qualified[pi],parent=parent,fields=[],methods=[]);metadata.append(record)
  flags=byte()
  record['flags']=flags
  if flags&4:interfaces.append(name)
  if flags&8:u()
  many(u());record['ctor']=u();labels[record['ctor']]=name+'.<init>';traits(name,record)
 for name,record in zip(classes,metadata):
  record['cctor']=u();labels[record['cctor']]=name+'.<static>'
  record['static']=dict(fields=[],methods=[])
  traits(name,record['static'])
 for j in range(u()):labels[u()]='script'+str(j);traits('script'+str(j))
 if root:
  bodies=u();start=i
  for j in range(bodies):
   many(5);assert u()==0;many(5*u());traits('body')
  assert abc[i:]==abc[start:i]
 return dict(bodies=bodies if root else None,metadata=metadata,classes=classes,interfaces=interfaces,labels=labels,signatures=signatures,names=names,qualified=qualified,choices=choices,strings=strings)
globals().update(parse(abc,count,True))
starts=set();v=0x1000;delta=shift=0
for x in b[12425816:12425816+62812]:
 delta|=(x&127)<<shift
 if x&128:shift+=7;continue
 if not delta:break
 v+=delta;starts.add(v);shift=delta=0
if __name__=="__main__":print(hex(base),size,count,len(classes),bodies,sum(bool(x) for x in addresses),len(starts),sum(x in starts for x in addresses))
if __name__=="__main__":print([x for x in classes if x in ['Player','Game','Soldier','Enemy','Level','Gun','Weapon','Root','Bullet','Main']])
assert all(not x or x in starts for x in addresses)
if __name__=='__main__':
 (out/'methods.tsv').write_text('id\tname\tVA\n'+''.join(f'{j}\t{labels[j]}\t{x:#010x}\n' for j,x in enumerate(addresses)))
 (out/'root.abc').write_bytes(abc)
