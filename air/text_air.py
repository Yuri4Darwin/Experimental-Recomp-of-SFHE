"""Metrics and bitmap data for native AIR text drawn by CoreText."""
from pathlib import Path
import ctypes as C
from capture import png
lib=C.CDLL(str(Path(__file__).with_name('air_metal.dylib')))
D=C.c_double
U=C.c_uint
lib.air_text.argtypes=[C.c_char_p,C.c_char_p,D,U,U,U,D,C.POINTER(D),C.c_void_p,U,U,D,D]

def layout(field,fmt,w=0,h=0,dx=0.,dy=0.):
    if not (0<=w<=2048 and 0<=h<=2048):raise ValueError('text dimensions')
    metrics=(D*2)()
    data=C.create_string_buffer(w*h*4) if w*h else None
    style=int(bool(fmt['bold']))+2*int(bool(fmt['italic']))
    align={'left':0,'center':1,'right':2}[fmt['align']]
    if not lib.air_text(field['text'].encode(),fmt['font'].encode(),fmt['size'],fmt['color'],style,align,
                        field['width'],metrics,data,w,h,dx,dy):raise ValueError('text layout')
    return png(w,h,data.raw) if data else tuple(metrics)
