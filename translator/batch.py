from engine import *
for j in queue:
 if addresses[j]:generate(j)
print(len(plans),sum(map(len,plans.values())),[(m,n,examples[m]) for m,n in fail.most_common(20)],flush=True)
(out/'pending.tsv').write_text('id\tVA\top\targs\n'+''.join('%s\t%s\t%s\t%s\n'%x for x in issues))
if '--scan' in sys.argv:sys.exit()
header=e.src[0].split('int arm_1274')[0]+'int dispatch(U,U,ARGS);\n'
groups=[];chunk=[];n=0
for j,body in plans.items():
 if j in (465,467):continue
 chunk.append(j);n+=len(body)
 if n>=14500:groups.append(chunk);chunk=[];n=0
if chunk:groups.append(chunk)
groups.append([j for j in (465,467) if j in plans])
def compile_part(name,source):
 (folder/(name+'.c')).write_text(source)
for i,chunk in enumerate(groups):
 parts=[header]
 for j in chunk:
  parts.append('int arm_%d(ARGS){U z=0,n=0,c=0,v=0,fn=0,fz=0,fc=0,fv=0,A,B,addr;Q bits;int st;'%j)
  for pc,line in sorted(plans[j].items()):
   parts.append(f'L{pc:x}: if(!trace[0])return 7;trace[0]--;trace[1]={pc};{line}')
  parts.append('return 5;}')
 compile_part(f'part{i:02}', '\n'.join(parts))
 print(i+1,len(chunk),flush=True)
link=header+''.join(f'int arm_{j}(ARGS);\n' for j in plans)
link+='''int dispatch(U site,U dest,ARGS){
 if(trace[2]>=80)return 8;
 int result;trace[2]++;
 switch(dest){
 case 0x517dfc:case 0x9cd778:case 0x517e54:case 0x51b690:case 0x517c98:case 0x24c11c:result=4;break;
 case 0x9cd508:put(r,__builtin_fmod(pair(r),pair(r+2)));result=0;break;
 case 0x9cd4d8:put(r,__builtin_floor(pair(r)));result=0;break;
'''
link+=''.join(f'case {addresses[j]}:result=arm_{j}(r,d,m,hook,trace);break;\n' for j in plans)
link+='default:trace[3]=dest;result=hook?hook(site,dest,r,m):1;}trace[2]--;return result;}'
compile_part('link',link)
