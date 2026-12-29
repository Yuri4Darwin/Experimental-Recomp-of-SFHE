"""Replay a live game batch with the same atlas and nearest sampling on both APIs."""
import ctypes as C
from pathlib import Path
import sys
probe = C.CDLL(str(Path(sys.argv[1]).resolve()))
from metal import Metal, lib, P, U
from preview import run

probe.sfhe_vk_render.argtypes = [P,U,P,U,P,P,U,U,P,U,U]
probe.atlas_pixels.argtypes = [P,P,C.c_size_t,P]
draw = lib.air_draw
checked = False

def compare(ptr, handle, vb, length, ib, count, params, options):
    global checked
    if not checked and handle and params[80] in (1,2):
        wh = (U*2)()
        atlas = C.create_string_buffer(2048*2048*4)
        assert probe.atlas_pixels(handle, atlas, len(atlas), wh)
        w,h = 1024,768
        reference = Metal()
        try:
            assert reference.configure(w,h,0,0,False)
            assert lib.air_clear(reference.ptr,0,0,0,0,1,0,1)
            assert draw(reference.ptr,handle,vb,length,ib,count,params,0)
            reference.render()
            pixels = reference.pixels()
        finally:
            reference.close()
        if pixels.count(b'\x00') < len(pixels)-4096:
            output = C.create_string_buffer(len(pixels))
            assert probe.sfhe_vk_render(vb,length//32,ib,count,params,atlas,*wh,output,w,h)==0
            errors = sum(abs(a-b)>2 for a,b in zip(pixels,output.raw))
            print('Game batch',count//3,'triangles, atlas',*wh,'channel differences >2:',errors)
            assert errors < len(pixels)//1000
            checked = True
    return draw(ptr,handle,vb,length,ib,count,params,options)

lib.air_draw = compare
try:
    run(60,False,False,save=False,sound=False)
    assert checked, 'No visible textured batch'
finally:
    lib.air_draw = draw
