from timing import fps_cap, samples
assert [fps_cap(v) for v in ("30","60","120","0","90","bad",None)]==[30,60,120,30,30,30,30]
for rate in (30,60,120):
    assert len(samples(rate,0))==rate//30
    assert samples(rate,0)[-1]==1
    assert samples(rate,.05)==(1.,)
    assert samples(rate,.025)==(1.,)
print("Frame cap, interpolation and overload tests passed")
