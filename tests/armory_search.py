"""String.indexOf with an untagged string argument and a tagged result."""
from host import Air

air = Air()
regs = [0]*16
regs[13] = air.alloc(32)
regs[1] = next(k for k, v in air.multinames.items() if v == 'indexOf')
regs[3] = 0xa5000000
for text, needle, pos in [('sfheHdInvincibilityPack', 'power', -1), ('weapon', 'we', 0), ('weapon', 'on', 4),
                          ('weapon', 'x', -1), ('weapon', '', 0)]:
    regs[2] = air.intern(text) | 2
    air.put(regs[13], regs[2])
    air.put(regs[13]+4, air.intern(needle))
    assert air.foreign(0x4c12a4, 0x51d2b0, regs, air.m) == 0
    assert air.export_atom(regs[0]) == pos
print('Armory item ID search passed')
