from index import *
import subprocess as sp,re,os,sys,bisect
os.environ['TMPDIR']=str(out.resolve())
folder=out/'batch';folder.mkdir(exist_ok=True)
import emit32 as e
queue=[int(line) for line in (out/'queue.txt').read_text().splitlines()]
bounds=sorted(starts)
addresses=list(addresses)
ends={x:bounds[bisect.bisect(bounds,x)] for x in addresses if x}
dis=sp.check_output(['xcrun','llvm-objdump','-d','--triple=armv7-apple-ios',f'--start-address={min(ends)}',f'--stop-address={max(ends.values())}',str(app/'Extraction HD')],text=True)
ins={}
for line in dis.splitlines():
 g=re.match(r'\s*([0-9a-f]+):\s+([0-9a-f]{8})\s+(\S+)\s*(.*)',line)
 if g:
  x,raw,mn,args=g.groups();pc=int(x,16)
  assert words(pc,1)[0]==int(raw,16)
  ins[pc]=(raw,mn,args.split('@')[0].split('<')[0].strip())
from collections import Counter
fail=Counter();examples={};issues=[];plans={}
def decode(pc):
 raw,mn,args=ins[pc];op=mn.split('.')[0];cond='1'
 if raw[0]!='e':
  cond=e.conditions[op[-2:]];op=op[:-2]
 return op,cond,mn,args
def generate(j):
 base=addresses[j];end=ends[base];todo=[base];lines={};bad=[]
 while todo:
  pc=todo.pop()
  if pc in lines:continue
  assert base<=pc<end
  raw,mn,args=ins[pc];e.pc=pc
  try:
   op,c,mn,a=decode(pc)
   stop=False;targets=[]
   if op=='b':
    targets=[int(a,0)];stop=True;s=e.emit(op,a)
   elif op=='add' and a.startswith('pc,'):
    _,left,right=a.split(', ')
    gap=0 if decode(pc-8)[3]==f'{right}, pc, #4' else 4
    assert decode(pc-8-gap)[3]==f'{right}, pc, #{4+gap}' and decode(pc-4)[3].startswith(f'{left}, [{right}, ') and decode(pc-12-gap)[2]=='bhi'
    n=int(decode(pc-16-gap)[3].split('#')[1],0)+1
    assert 0<n<256
    targets=sorted(set((pc+4+x)&0xffffffff for x in words(pc+4,n)))
    s='switch('+e.reg(left)+'+'+e.reg(right)+'){'+''.join(f'case {y}:goto L{y:x};' for y in targets)+'default:return 3;}';stop=True
   elif op in ('bl','blx'):
    dst=e.reg(a) if op=='blx' else a
    stop=dst in ('0x517dfc','0x9cd778','0x517e54','0x51b690','0x517c98','0x24c11c','0x421938','0x424f08')
    s=f'addr={dst};r[14]={pc+4};if((st=dispatch({pc},addr,r,d,m,hook,trace)))return st;'
    if j>=1750 and dst in ('0x24b888','0x1ff3f8','0x1e6a8c','0x2e9b40','0x2e9a60'):
     stop=True;s+= 'return 4;'
    if dst in ('0x421938','0x424f08'):s+='return 4;'
   else:
    stop=op=='pop' and 'pc' in a
    if op=='bx' and a=='lr':s='r[15]=r[14];return 0;';stop=True
    elif op in ('ldr','str') and (a.endswith('!') or '],' in a):
     match=re.fullmatch(r'(r\d+|lr), \[sp, #-0x4\]!',a)
     if match and op=='str':s='r[13]-=4;W(U,r[13],'+e.reg(match[1])+');'
     elif op=='ldr' and a.endswith(', [sp], #4'):s=e.reg(a.split(',')[0])+'=R(U,r[13]);r[13]+=4;'
     elif a.endswith(']!'):
      dest,baseR,off=a[:-2].replace('[','').split(', ')
      assert dest!=baseR and off.startswith('#')
      s=e.reg(baseR)+'+='+e.reg(off)+';'+e.emit(op,f'{dest}, [{baseR}]')
     elif '], #' in a:
      dest,ptr,off=a.replace('[','').replace(']','').split(', ')
      assert dest!=ptr and off.startswith('#') and dest!='pc'
      s=e.emit(op,f'{dest}, [{ptr}]')+e.reg(ptr)+'+='+e.reg(off)+';'
     else:raise ValueError
    elif op in ('cmp','and','add','sub','tst','orr','eor','bic') and not (op in ('add','orr','bic') and 'lsl' in a) and re.search(r', (lsl|lsr|asr) [#r]',a):
     pp=a.split(', ');kind,shift=pp.pop().split()
     rhs=e.reg(pp.pop());t=e.reg(pp[0]);y=e.reg(pp[-1])
     assert shift.startswith('#') or kind=='lsl'
     if shift.startswith('#'):
      n=int(shift[1:],0);assert 0<n<32
      exp={'asr':f'((U)((int){rhs}>>{n}))','lsl':f'({rhs}<<{n})','lsr':f'({rhs}>>{n})'}[kind]
      s=f'B={exp};'
     else:s=f'addr={e.reg(shift)}&255u;B=addr<32?{rhs}<<addr:0u;'
     if op=='cmp':s+=f'A={t};z=A==B;c=A>=B;n=(A-B)>>31;v=((A^B)&(A^(A-B)))>>31;'
     elif op=='tst':
      assert kind=='lsl'
      if shift.startswith('#'):s+=f'c=({rhs}>>(32-{n}))&1;'
      else:s+=f'if(addr)c=addr>32?0:({rhs}>>(32-addr))&1;'
      s+=f'z=!({t}&B);n=({t}&B)>>31;'
     else:s+=t+'='+y+{'add':'+','sub':'-','and':'&','orr':'|','eor':'^','bic':'&~'}[op]+'B;'
    elif op=='lsr' and '#' not in a:
     t,y,q=map(e.reg,a.split(', '));s=f'addr={q}&255u;{t}=addr<32?{y}>>addr:0u;'
    elif op in ('strb','ldrb','ldrh','strh','ldrsb','ldrsh') and '], #' in a:
     t,y,q=a.replace('[','').replace(']','').split(', ')
     assert t!=y and q.startswith('#')
     typ={'strb':'unsigned char','ldrb':'unsigned char','ldrh':'unsigned short','strh':'unsigned short','ldrsb':'signed char','ldrsh':'short'}[op]
     s=(f'{e.reg(t)}=R({typ},{e.reg(y)});' if op.startswith('ldr') else f'W({typ},{e.reg(y)},{e.reg(t)});')+e.reg(y)+'+='+e.reg(q)+';'
    elif op=='strh' and a.endswith(']'):
     dst,p=a.split(', ',1);pp='+'.join(map(e.reg,p[1:-1].split(', ')))
     s=f'W(unsigned short,{pp},{e.reg(dst)});'
    elif op=='smull':
     lo,hi,y,q=map(e.reg,a.split(', '));s=f'bits=(long long)(int){y}*(int){q};{lo}=bits;{hi}=bits>>32;'
    elif op=='sbc':
     t,y,q=map(e.reg,a.split(', '));s=f'{t}={y}-{q}-!c;'
    elif op=='adc' and a.endswith(', asr #31'):
     t,y,q=map(e.reg,a.split(', asr')[0].split(', '));s=f'{t}={y}+((U)((int){q}>>31))+c;'
    elif op=='vldmia' and a.endswith('{s0, s1}'):
     s='d[0].q=R(Q,'+e.reg(a.split(',')[0])+');'
    elif op=='umull':
     lo,hi,y,q=map(e.reg,a.split(', '));s=f'bits=(Q){y}*{q};{lo}=bits;{hi}=bits>>32;'
    elif op=='mla':
     t,y,q,r=map(e.reg,a.split(', '));s=f'{t}={y}*{q}+{r};'
    elif op=='uxth':
     t,y=map(e.reg,a.split(', '));s=f'{t}={y}&65535u;'
    elif op in ('adds','subs','adc','rsbs'):
     t,y,q=map(e.reg,a.split(', '))
     if op=='rsbs':y,q=q,y
     if op=='adc':s=f'{t}={y}+{q}+c;'
     elif op=='adds':s=f'A={y};B={q};{t}=A+B;n={t}>>31;z=!{t};c={t}<A;v=(~(A^B)&(A^{t}))>>31;'
     else:s=f'A={y};B={q};{t}=A-B;n={t}>>31;z=!{t};c=A>=B;v=((A^B)&(A^{t}))>>31;'
    elif op=='teq' and a.endswith(', asr #31'):
     t,y=map(e.reg,a.split(', asr')[0].split(', '));s=f'A={t}^((U)((int){y}>>31));n=A>>31;z=!A;c=({y}>>30)&1u;'
    elif op=='strd':
     t,y,addr=a.split(', ',2);p1=addr[1:-1].split(', ')
     assert len(p1)<=2
     s='addr='+'+'.join(map(e.reg,p1))+';W(U,addr,'+e.reg(t)+');W(U,addr+4,'+e.reg(y)+');'
    elif (op in ('orr','bic') and 'lsl r' in a) or (op=='lsl' and '#' not in a):
     p=a.replace('lsl ','').split(', ');v,q=map(e.reg,p[-2:])
     first='' if op=='lsl' else e.reg(p[1])+('|' if op=='orr' else '&~')
     s=f'addr={q}&255u;'+e.reg(p[0])+f'={first}(addr<32?{v}<<addr:0u);'
    elif op in ('lsl','lsr','asr'):
     t,y,q=a.split(', ');assert q.startswith('#') and 0<int(q[1:],0)<32
     s=e.reg(t)+'='+('(int)' if op=='asr' else '')+e.reg(y)+('<<' if op=='lsl' else '>>')+e.reg(q)+';'
    elif op in ('tst','cmn'):
     t,y=map(e.reg,a.split(', '))
     s=f'A={t};B={y};'+('z=!(A&B);n=(A&B)>>31;' if op=='tst' else 'z=!(A+B);n=(A+B)>>31;c=(A+B)<A;v=(~(A^B)&(A^(A+B)))>>31;')
    elif op in ('ldrsh','ldrh','ldrb','strb'):
     assert '!' not in a and '],' not in a
     dst,p=a.split(', ',1);assert p.startswith('[') and p.endswith(']')
     pp='+'.join(map(e.reg,p[1:-1].split(', ')))
     typ={'ldrsh':'short','ldrh':'unsigned short','ldrb':'unsigned char','strb':'unsigned char'}[op]
     s=f'W({typ},{pp},{e.reg(dst)});' if op=='strb' else f'{e.reg(dst)}=R({typ},{pp});'
    elif op=='uxtb':
     t,y=map(e.reg,a.split(', '));s=f'{t}={y}&255u;'
    elif op in ('mul','vnmul'):
     t,y,q=map(e.reg,a.split(', '));s=f'{t}={y}*{q};' if op=='mul' else f'{t}=-({y}*{q});'
    elif op=='orr' and 'lsl #' in a:
     t,y,q,l=a.split(', ');s=e.reg(t)+'='+e.reg(y)+'|('+e.reg(q)+'<<'+e.reg(l[4:])+');'
    elif op=='vdiv':
     t,y,q=map(e.reg,a.split(', '));assert mn.endswith('.f64');s=f'{t}={y}/{q};'
    elif op=='vsqrt':
     t,y=map(e.reg,a.split(', '));assert mn.endswith('.f64');s=f'{t}=__builtin_sqrt({y});'
    elif op=='add' and 'lsl #' in a:
     t,y,q,l=a.split(', ');s=e.reg(t)+'='+e.reg(y)+'+('+e.reg(q)+'<<'+e.reg(l[4:])+');'

    elif op=='vcvt' and mn.endswith('.f64.s32'):
     t,y=map(e.reg,a.split(', '));s=f'{t}=(double)(int){y};'
    elif op in ('stm','ldm','stmib','ldmib','vldmia','vstmia') and re.fullmatch(r'(r\d+|sp|lr), \{[dlr0-9, ]+\}',a):
     t,y=a.split(', {');s='addr='+e.reg(t)+';'
     for i,z in enumerate(y[:-1].split(', ')):
      size=8 if op.startswith('v') else 4;typ='Q' if size==8 else 'U'
      pos=size*(i+int(op.endswith('ib')));reg=e.reg(z).replace('.f','.q')
      s+=f'W({typ},addr+{pos},{reg});' if 'stm' in op else f'{reg}=R({typ},addr+{pos});'
    else:
     assert not a.startswith('pc,') and '!' not in a and '],' not in a
     assert not re.search(r'\b(d(?:1[6-9]|[23]\d)|s(?:3[2-9]|[4-9]\d))\b',a)
     if op in ('add','sub','mov','bic','and','eor','orr','rsb','cmp','mvn'):assert 'lsl' not in a and 'lsr' not in a and 'asr' not in a
     if op=='vcvt':assert mn.endswith(('.s32.f64','.f64.u32'))
     if op in ('vadd','vsub','vmul','vneg','vabs','vcmpe'):assert mn.endswith('.f64')
     s=e.emit(op,a)
   if not stop or c!='1':targets.append(pc+4)
   if not all(base<=t<end and t in ins for t in targets):raise ValueError
   todo.extend(targets)
   lines[pc]=f'if({c}){{{s}}}' if c!='1' else s
  except (ValueError,KeyError,IndexError,AssertionError,TypeError):
   fail[mn]+=1;examples[mn]=a;bad.append((pc,mn,a));lines[pc]='return 6;'
 if bad:
  issues.extend((j,hex(p),m,a) for p,m,a in bad)
 else:plans[j]=lines
