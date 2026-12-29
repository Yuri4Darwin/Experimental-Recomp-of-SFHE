"""Test both guest allocator bounds and translated writes past 128 MiB."""
from host import Air, lib

air = Air()
air.cursor = (128 << 20) - 16
block = air.alloc(32)
assert block + 32 > 128 << 20
assert len(air.m) == lib.air_guest_capacity()
player = air.new('Player', grav1=0.25)
air.call(1398, player, 1)
assert air.get(player, 'gravity') == 0.25
air.cursor = len(air.m) - 16
assert air.alloc(16) == len(air.m) - 16
try:
    air.alloc(1)
except MemoryError:
    print('Extended guest memory and upper bound passed')
else:
    raise AssertionError('The allocator crossed its upper bound')
