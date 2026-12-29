"""Reproduce the numeric text conversion used by Scene_Armory.Update."""
import struct
from host import Air

air = Air()
regs = [0]*16
regs[13] = air.alloc(32)
air.put(regs[13], 15)
for value, expected in [(2.5, '2.5'), (1.5, '1.5'), (0.5, '0.5'), (2.0, '2'), (-0.0, '0'), (12.125, '12.125'),
                        (1e-6, '0.000001'), (1e-7, '1e-7'), (1e21, '1e+21'),
                        (float('inf'), 'Infinity'), (-float('inf'), '-Infinity'),
                        (float('nan'), 'NaN')]:
    regs[1:3] = struct.unpack('<II', struct.pack('<d', value))
    assert air.foreign(0x1c9a9c, 0x221d58, regs, air.m) == 0, value
    assert air.string(regs[0]) == expected, value
print('Armory numeric text passed')
