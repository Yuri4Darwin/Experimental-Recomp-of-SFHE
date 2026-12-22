def fps_cap(value):
    return {'30':30,'60':60,'120':120}.get(str(value),30)

def samples(rate,elapsed):
    # Skip intermediate poses if an update consumed their presentation budget.
    steps=rate//30
    return tuple(n/steps for n in range(1,steps+1) if n==steps or elapsed<n/rate)
