from pathlib import Path
import subprocess as sp,os
os.chdir(Path(__file__).resolve().parent)
os.environ['TMPDIR']=str(Path('obj').resolve())
src=Path('../batch/runtime_link.c').read_text()
needle='int dispatch(U site,U dest,ARGS){'
assert src.count(needle)==1
# Only a host-owned global may bypass the generic AVM property lookup.
src=src.replace(needle,needle+'''
 U pos=7+(trace[6]++%64)*6;trace[pos]=site;trace[pos+1]=dest;for(int z=0;z<4;z++)trace[pos+2+z]=r[z];
 if((dest==0x418070 || dest==0x13fbb0 || dest==0x13fd84 || dest==0x51ffa8 || dest==0x51b140 || dest==0x51f974 || dest==0x2fa100 || dest==0x519a6c || dest==0x51c6e8 || dest==0x13d9a4 || dest==0x1381c4 || dest==0x535678 || dest==0x18a2a4 || dest==0x51f60c || dest==0x365cc0 || dest==0x269a84 || dest==0x51e278 || dest==0x51a4ec || dest==0x51ef48 || dest==0x2452cc || dest==0x244f90 || dest==0x51f334 || dest==0x3569dc || dest==0x356f78 || dest==0x3a1900 || dest==0x3a1a88 || dest==0x3a4280 || dest==0x392ef8 || dest==0x393028 || dest==0x395594 || dest==0x39ace4 || dest==0x39af6c || dest==0x39c36c || dest==0x39c47c || dest==0x143978 || dest==0x141f38 || dest==0x1cd66c || dest==0x13ffd8 || dest==0x13ff2c || dest==0x51c1a8 || dest==0x1cd7c4 || dest==0x51ed08 || dest==0x520458 || dest==0x1c8464 || dest==0x34cdc0 || dest==0x51e770 || dest==0x51dce0 || dest==0x34ccec || dest==0x1c8c54 || dest==0x2adfd4 || dest==0x51b3c4 || dest==0x1896b4 || dest==0x383350 || dest==0x1956d4 || dest==0x195d98 || dest==0x1c9908 || dest==0x51fb64 || dest==0x36e988 || dest==0x36f744 || dest==0x51d2b0 || dest==0x51ab3c || dest==0x5358ec || dest==0x51e4cc || dest==0x24f0d4 || dest==0x51e844 || dest==0x51fa70 || dest==0x51fd88 || dest==0x1c5b38 || dest==0x51d490 || dest==0x3534a4 || dest==0x353404 || dest==0x51b69c || dest==0x51fc74 || dest==0x51dc80 || dest==0x244bbc || dest==0x51bb44 || dest==0x5357bc || dest==0x2316c4 || dest==0x24506c || dest==0x51bf64 || dest==0x51a9d0 || dest==0x51c37c || dest==0x51d7dc || dest==0x234ffc || dest==0x2276b0 || dest==0x5189cc || dest==0x144550 || dest==0x227a78 || dest==0x2277c4 || dest==0x2279ac || dest==0x51f1e8 || dest==0x51e3b8 || dest==0x22865c || dest==0x51add8 || dest==0x51cff0 || dest==0x51c78c || dest==0x51c598 || dest==0x51c458 || dest==0x24ed50 || dest==0x51c300 || dest==0x24b8b8 || dest==0x1cb59c) && hook){int h=hook(site,dest,r,m);if(h!=99)return h;}
''')
files=sorted(Path('obj').glob('part*.o'))+[Path('obj/runtime.o')]
assert len(files)==23
sp.run(['clang','-arch','arm64','-dynamiclib','-fno-ident','-Wl,-install_name,@rpath/air_core.dylib',*map(str,files),'-x','c','-','-o','air_core.dylib'],input=src,text=True,check=True)
