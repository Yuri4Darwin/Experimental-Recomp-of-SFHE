"""Run with the compiled game's runtime and extracted resources."""
from host import Air

a = Air()
regs = [0]*16
regs[13] = a.alloc(64)
equipment = a.import_atom({"char": 0, "gun": 0})
for name in ("char", "gun"):
    owned = a.import_atom([0])
    regs[1:4] = equipment, regs[13]+16, a.import_atom(2)
    a.put(regs[2], a.intern(name))
    assert a.foreign(0x4c012c, 0x24e6e8, regs, a.m) == 0
    assert a.export_atom(equipment)[name] == 2
    regs[2:4] = owned, 0xa7000000
    a.put(regs[13], owned)
    a.put(regs[13]+4, 2)
    for expected in (-1, 1):
        regs[1] = next(k for k,v in a.multinames.items() if v == "indexOf")
        assert a.foreign(0x4c01f4, 0x51d2b0, regs, a.m) == 0
        assert a.export_atom(regs[0]) == expected
        if expected == -1:
            regs[1] = next(k for k,v in a.multinames.items() if v == "push")
            assert a.foreign(0x4c027c, 0x51cff0, regs, a.m) == 0
    assert a.export_atom(owned) == [0,2]
print("Armory equipment and ownership checks passed")
