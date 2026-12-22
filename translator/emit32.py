from index import words,addresses
src=['''typedef unsigned U;typedef unsigned long long Q;
typedef union {Q q;double f;U s[2];} D;
typedef int (*Hook)(U,U,U*,unsigned char*);
#define R(T,A) ({ U p_=(A); if(p_>16777216-sizeof(T))return 2; T tmp_;__builtin_memcpy(&tmp_,m+p_,sizeof(T));tmp_;})
#define W(T,A,V) do{U p_=(A);if(p_>16777216-sizeof(T))return 2;T tmp_=(V);__builtin_memcpy(m+p_,&tmp_,sizeof(T));}while(0)
static U cv(double x){return x!=x?0:x>=2147483647?2147483647:x<=-2147483648.?0x80000000u:(U)(int)x;}
static double pair(U *r){return ((D){.q=r[0]|((Q)r[1]<<32)}).f;}
static void put(U*r,double x){Q q=((D){.f=x}).q;r[0]=q;r[1]=q>>32;}
#define ARGS U*r,D*d,unsigned char*m,Hook hook,U*trace
int arm_1274(ARGS); int arm_1643(ARGS);int arm_1638(ARGS);int arm_133(ARGS);int arm_134(ARGS);int arm_135(ARGS);int arm_136(ARGS);
''']
conditions={'hs':'c','ge':'n==v','vs':'v','vc':'!v','eq':'z','ne':'!z','lo':'!c','hi':'c&&!z','ls':'!c||z','mi':'n','pl':'!n','lt':'n!=v','gt':'!z&&n==v','le':'z||n!=v'}
def reg(t):
 if t.startswith('#'):return f'{int(t[1:],0)&0xffffffff}u'
 if t=='pc':return str(pc+8)+'u'
 if t in ('lr','sp'):return 'r[14]' if t=='lr' else 'r[13]'
 if t.startswith('r'):return 'r['+str(int(t[1:]))+']'
 if t.startswith('s'):return f'd[{int(t[1:])//2}].s[{int(t[1:])%2}]'
 if t.startswith('d'):return f'd[{int(t[1:])}].f'
 raise ValueError(t)
def emit(op,args):
 a=args.split(', ');x=a[0]
 if op=='b':return f'goto L{int(x,0):x};'
 if op in ('bl','blx'):
  dst=reg(x) if op=='blx' else x
  body={'0x50ca10':'if((st=arm_1643(r,d,m,hook,trace)))return st;','0x4451f0':'if((st=arm_1274(r,d,m,hook,trace)))return st;','0x9cd508':'put(r,__builtin_fmod(pair(r),pair(r+2)));','0x9cd4d8':'put(r,__builtin_floor(pair(r)));','0x50ac08':'if((st=arm_1638(r,d,m,hook,trace)))return st;','0x517dfc':'return 4;'}.get(dst,f'if(!hook)return 1;if((st=hook({pc},{dst},r,m)))return st;')
  if op=='blx':
   body='switch('+dst+'){'+''.join(f'case {addresses[k]}:st=arm_{k}(r,d,m,hook,trace);break;' for k in range(133,137))+'default:'+body+'st=0;}if(st)return st;'
  return f'r[14]={pc+4};'+body
 if op in ['push','pop','vpush','vpop']:
  arr=args[1:-1].split(', ');push='push' in op
  size=8 if op.startswith('v') else 4
  s=f'r[13]-={size*len(arr)};' if push else ''
  for i,t in enumerate(arr):
   addr=f'r[13]+{size*i}u';typ='Q' if size==8 else 'U'
   dest='r[15]' if t=='pc' else reg(t).replace('.f','.q')
   s+=f'W({typ},{addr},{dest});' if push else f'{dest}=R({typ},{addr});'
  if not push:s+=f'r[13]+={size*len(arr)};'
  return s+('return 0;' if 'pc' in arr else '')
 if op=='str' and args=='r8, [sp, #-0x4]!':return 'r[13]-=4;W(U,r[13],r[8]);'
 if op=='ldr' and args=='r8, [sp], #4':return 'r[8]=R(U,r[13]);r[13]+=4;'
 if op in ('ldr','str','ldrd','vldr','vstr'):
  addr=args.split('[')[1].split(']')[0].split(', ')
  p=reg(addr[0])
  if len(addr)>1:p+='+'+reg(addr[1])+(' *4u' if len(addr)==3 else '')
  if len(addr)>2:assert addr[2]=='lsl #2'
  if op=='ldrd':return f'addr={p};{reg(x)}=R(U,addr);{reg(a[1])}=R(U,addr+4);'
  dest=reg(x).replace('.f','.q');typ='Q' if x.startswith('d') else 'U'
  return f'{dest}=R({typ},{p});' if 'ld' in op else f'W({typ},{p},{dest});'
 if op=='vmrs':return 'n=fn;z=fz;c=fc;v=fv;'
 if x=='pc':
  assert pc==0x50af64
  targets=sorted(set(0x50af68+y for y in words(0x50af68,6)))
  return 'switch(r[2]+r[3]){'+''.join(f'case {y}:goto L{y:x};' for y in targets)+'default:return 3;}'
 t,y,*rest=map(reg,a);q=rest[0] if rest else ''
 if op=='cmp':return f'A={t};B={y};z=A==B;c=A>=B;n=(A-B)>>31;v=((A^B)&(A^(A-B)))>>31;'
 if op=='vcmpe':return f'fn={t}<{y};fz={t}=={y};fc=!fn;fv=!(fn||fz||{t}>{y});'
 if op=='vmov':
  if not q:return f'{t}={y};'
  if x.startswith('d'):return t.replace('.f','.q')+f'={y}|((Q){q}<<32);'
  return 'bits='+q.replace('.f','.q')+f';{t}=bits;{y}=bits>>32;'
 if op=='vcvt':return f'{t}=cv({y});' if x.startswith('s') else f'{t}=(double){y};'
 expr={'vsub':y+'-'+q,'add':y+'+'+q,'sub':y+'-'+q,'rsb':q+'-'+y,'and':y+'&'+q,'bic':y+'&~'+q,'orr':y+'|'+q,'eor':y+'^'+q,'mov':y,'mvn':'~'+y,'vabs':f'__builtin_fabs({y})','vmul':y+'*'+q,'vadd':y+'+'+q,'vneg':'-'+y}[op]
 return t+'='+expr+';'
