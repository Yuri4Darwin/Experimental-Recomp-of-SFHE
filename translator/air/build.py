from pathlib import Path
import subprocess as sp,os,concurrent.futures as cf
os.chdir(Path(__file__).resolve().parent)
Path('obj').mkdir(exist_ok=True)
os.environ['TMPDIR']=str(Path('obj').resolve())
src=Path('../batch')
GUEST_BYTES=512 << 20
def build(p):
 obj=Path('obj')/(p.stem+'.o')
 text=p.read_text()
 # The ARM image is loaded at preferred addresses. Enforce the null page,
 # immutable text/linkedit and the memory boundaries in the generated code.
 text=text.replace('if(p_>16777216-sizeof(T))return 2;', 'if(p_<4096||p_>16777216-sizeof(T)){trace[4]=p_;return 2;}')
 text=text.replace('if(p_>16777216-sizeof(T))return 2;', 'if(p_<4096||p_>16777216-sizeof(T)){trace[4]=p_;return 2;}')
 text=text.replace('if(p_<4096||p_>16777216-sizeof(T)){trace[4]=p_;return 2;}T tmp_=', 'if(p_<0xa61000u||(p_>0xbe2000u-sizeof(T)&&p_<0xc65000u)||p_>16777216-sizeof(T)){trace[4]=p_;return 2;}T tmp_=')
 assert '0xa61000u' in text
 text=text.replace('p_>16777216-sizeof(T)',f'p_>{GUEST_BYTES}-sizeof(T)')
 if p.name=='part00.c':
  text+=f'\nunsigned air_guest_capacity(void){{return {GUEST_BYTES}u;}}\n'
 if obj.exists() and obj.stat().st_mtime>max(p.stat().st_mtime,Path(__file__).stat().st_mtime):return str(obj)
 sp.run(['clang','-arch','arm64','-O0','-ffp-contract=off','-fno-ident','-x','c','-c','-','-o',str(obj)],input=text,text=True,check=True)
 return str(obj)
with cf.ThreadPoolExecutor(2) as pool:
 files=list(pool.map(build,[*sorted(src.glob('part*.c')),src/'runtime.c',src/'runtime_link.c']))
sp.run(['clang','-arch','arm64','-dynamiclib','-Wl,-install_name,@rpath/air_core.dylib',*files,'-o','air_core.dylib'],check=True)
print(len(files),'objects')
sp.run(['python3','-B','relink.py'],check=True)
