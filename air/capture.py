"""Lossless PNG encoding for the RGBA8 back buffer."""
import struct,zlib

def png(width,height,rgba):
    if len(rgba)!=width*height*4:raise ValueError("invalid RGBA buffer")
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    scan=b''.join(b'\0'+rgba[i:i+4*width] for i in range(0,len(rgba),4*width))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress(scan))+chunk(b'IEND',b''))
