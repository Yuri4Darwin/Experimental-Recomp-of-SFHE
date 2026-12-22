from engine import *
import collections
root={x for x in addresses if x}
counts=collections.Counter()
def calls(text):
 return [int(x,16) for x in re.findall(r'addr=(0x[0-9a-f]+);r\[14\]',text)]
for f in folder.glob('part*.c'):counts.update(calls(f.read_text()))
special={0x9cd508,0x9cd4d8,0x517dfc,0x9cd778,0x517e54,0x51b690,0x517c98,0x24c11c}
done=set(root)|special
rows=[];wrappers=[]
for level in range(1,100):
 todo=[x for x,n in counts.most_common() if x not in done]
 if not todo:break
 done.update(todo);current=[]
 for x in todo:
  result='stub_o_indirizzo_esterno'
  if x in starts and x<bounds[-1]:
   end=bounds[bisect.bisect(bounds,x)]
   if not (words(x,1)[0]>>16==0xe92d or (words(x,1)[0]>>16==0xe24d and words(x+4,1)[0]>>16==0xe92d)) or x%4 or end%4:result='modo_o_prologo_da_verificare'
   else:current.append((x,end));continue
  rows.append((x,level,result,0))
 if not current:break
 # Disassemble nearby helpers together, avoiding gaps between distinct regions.
 spans=[]
 for x,y in sorted(current):
  if spans and x-spans[-1][1]<8192:spans[-1][1]=y
  else:spans.append([x,y])
 for lo,hi in spans:
  data=sp.check_output(['xcrun','llvm-objdump','-d','--triple=armv7-apple-ios',f'--start-address={lo}',f'--stop-address={hi}',str(app/'Extraction HD')],text=True)
  for line in data.splitlines():
   g=re.match(r'\s*([0-9a-f]+):\s+([0-9a-f]{8})\s+(\S+)\s*(.*)',line)
   if g:
    x,raw,mn,args=g.groups();pc=int(x,16)
    if words(pc,1)[0]==int(raw,16):ins[pc]=(raw,mn,args.split('@')[0].split('<')[0].strip())
 for x,y in current:
  addresses.append(x);ends[x]=y;j=len(addresses)-1
  if x in ins:generate(j)
  if j not in plans:rows.append((x,level,'istruzioni_da_verificare',0));continue
  body=plans[j]
  counts.update(calls('\n'.join(body.values())))
  rows.append((x,level,'tradotto',len(body)))
 print(level,len(current),len(plans),flush=True)
(out/'runtime.tsv').write_text('VA\tlivello\tstato\tistruzioni\tsiti_BL\n'+''.join(f'{x:#x}\t{l}\t{state}\t{n}\t{counts[x]}\n' for x,l,state,n in rows))
(out/'runtime-pending.tsv').write_text('VA_funzione\tPC\top\targs\n'+''.join(f'{addresses[j]:#x}\t{p}\t{mn}\t{a}\n' for j,p,mn,a in issues))
header=e.src[0].split('int arm_1274')[0]+'int dispatch(U,U,ARGS);\n'
parts=[header];link=(folder/'link.c').read_text()
cases='';decl=''
for j,body in plans.items():
 name=f'native_{addresses[j]:x}'
 decl+=f'int {name}(ARGS);\n';cases+=f'case {addresses[j]}:result={name}(r,d,m,hook,trace);break;\n'
 parts.append(f'int {name}(ARGS){{U z=0,n=0,c=0,v=0,fn=0,fz=0,fc=0,fv=0,A,B,addr;Q bits;int st;')
 for pc,line in sorted(body.items()):parts.append(f'L{pc:x}: if(!trace[0])return 7;trace[0]--;trace[1]={pc};{line}')
 parts.append('return 5;}')
link=link.replace('int dispatch(U site',decl+'int dispatch(U site').replace('default:trace',cases+'default:trace')
(folder/'runtime.c').write_text('\n'.join(parts))
(folder/'runtime_link.c').write_text(link)
