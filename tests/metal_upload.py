"""Measure upload time for a generated RGBA image with a full mip chain."""
import struct
import zlib
import statistics
import time
from metal import Metal, lib

def chunk(tag, data):
    return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))

size = 256
png = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,6,0,0,0))
       +chunk(b'IDAT',zlib.compress((b'\x00'+bytes(range(256))*4)*size))+chunk(b'IEND',b''))
gpu = Metal()
texture = lib.air_texture(gpu.ptr,size,size)
assert texture
try:
    def upload(level):
        return lib.air_upload(gpu.ptr,texture,png,len(png),level,size,size)
    assert not upload(9)
    samples = []
    for _ in range(31):
        start = time.perf_counter()
        for level in range(9):
            assert upload(level)
        samples.append(1000*(time.perf_counter()-start))
    print('Median 9-level upload (ms)',round(statistics.median(samples[1:]),3))
finally:
    lib.air_close(texture)
    gpu.close()
