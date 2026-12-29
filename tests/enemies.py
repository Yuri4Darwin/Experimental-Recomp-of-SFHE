"""Test dynamic property access used by campaign enemy waves."""
from host import Air

a = Air()
enemy = a.new('Enemy')
stats = a.new('Stats_Chars')
extra = a.import_atom({'wave': 1})
a.set(enemy, 'stats', stats)
a.set(stats, 'extra', extra)

def property_atom(obj, field):
    regs = [0] * 16
    regs[1] = obj | 1
    regs[2] = next(k for k, v in a.multinames.items() if v == field)
    regs[13] = a.alloc(64)
    assert a.foreign(0, 0x24ed50, regs, a.m) == 0, field
    return regs[0]

assert property_atom(stats, 'extra') == extra
assert property_atom(enemy, 'stats') == stats | 1
for dead in (0, 1, 2):
    a.set(enemy, "dead", dead)
    assert property_atom(enemy, "dead") == (dead << 3 | 6)
print('Nested enemy properties passed')

# Player.takeCover can encounter an empty slot in the wave in Ice, Ice Baby.
regs = [0] * 16
regs[1] = next(k for k, v in a.multinames.items() if v == 'setActive')
regs[2] = 1  # AIR null atom
regs[3] = 0xa9000000
regs[13] = a.alloc(64)
a.put(regs[13], regs[2])
a.put(regs[13]+4, 1)
assert a.foreign(0x47292c, 0x51cff0, regs, a.m) == 0
assert regs[0] == 4
assert a.foreign(0x4661f0, 0x51cff0, regs, a.m) != 0
print('Empty cover slot handled only at the activation site')
