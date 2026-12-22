"""Small bounded guest ABI for local probes. No host addresses enter guest memory."""
import ctypes as C,struct,math
U=C.c_uint32
H=C.CFUNCTYPE(C.c_int,U,U,C.POINTER(U),C.c_void_p)
class Bridge:
 def __init__(self,m):
  self.m=m;self.hook=H(self.call);self.reset()
 def reset(self):
  self.next=0xd20000;self.live={};self.used=[]
 def call(self,site,k,r,mem):
  try:return self.apply(k,r)
  except Exception:return 1
 def apply(self,k,r):
  a,b,n=r[0],r[1],r[2]
  if k==0x9cd858:
   size=max(16,(a+15)&~15)
   if self.next+size>0xe80000:return 1
   r[0]=self.next;self.live[self.next]=size;self.next+=size
  elif k==0x9cd558:
   if a and a not in self.live:return 1
   if a:del self.live[a]
  elif k in (0x9cd898,0x9cd8a8,0x9cd8b8):
   if not any(x<=a and a+n<=x+size for x,size in self.live.items()):return 1
   if k==0x9cd8b8:self.m[a:a+n]=bytes([b&255])*n
   else:
    if b<4096 or b+n>len(self.m) or (k==0x9cd898 and abs(a-b)<n):return 1
    self.m[a:a+n]=self.m[b:b+n]
  elif k in (0x9cd278,0x9cd2e8,0x9cd348,0x9cd998,0x9cdd98):
   x,y=struct.unpack('<dd',struct.pack('<4I',*r[:4]))
   if not math.isfinite(x):return 1
   z=math.pow(x,y) if k==0x9cd998 else {0x9cd278:math.acos,0x9cd2e8:lambda v:math.copysign(math.ceil(v),v),0x9cd348:math.cos,0x9cdd98:math.sin}[k](x)
   r[0],r[1]=struct.unpack('<II',struct.pack('<d',z))
  else:return 1
  self.used.append(k);return 0
if __name__=='__main__':
 m=bytearray(1<<24);br=Bridge(m);r=(U*16)(33)
 assert br.apply(0x9cd858,r)==0
 a=r[0];assert a%16==0
 r[1]=65;r[2]=33;assert br.apply(0x9cd8b8,r)==0 and m[a:a+33]==b'A'*33
 r[2]=49;assert br.apply(0x9cd8b8,r)==1
 assert br.apply(0x9cd558,r)==0 and br.apply(0x9cd558,r)==1
 r[0]=0xffffffff;assert br.apply(0x9cd858,r)==1
 print('ABI checks OK')
