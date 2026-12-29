"""Reproduce the dynamic call made when a bullet hits a coin."""
from host import Air

air = Air()
coin = air.new('Coin', isStatic=1)
regs = [0] * 16
regs[1] = next(k for k, v in air.multinames.items() if v == 'setFall')
regs[2] = coin | 1
regs[3] = 0xa0000000
regs[13] = air.alloc(64)
air.put(regs[13], regs[2])
assert air.foreign(0x50aa20, 0x51cff0, regs, air.m) == 0
assert regs[0] == 4
assert air.get(coin, 'isStatic') == 0
assert air.get(coin, 'gravity') == 1
regs[2] = air.new('Player') | 1
assert air.foreign(0x50aa20, 0x51cff0, regs, air.m) != 0
print('Coin collision passed')
