"""Check offline armory actions on Metal using a copy of a post-intro test save."""
import json
from pathlib import Path
import sys
import tempfile

profile = json.loads(Path(sys.argv[1]).read_text())
profile.update(stars=90, gold=20000)
for level in profile['levels']:
    level.update(rank=7, time=700, kills=10)
profile['owned']['gun'] = [0]
profile['equipped']['gun'] = 0

from metal import Air, Metal, boot, resize
from pointer_air import Pointer
from preview import pump
from swf_air import load_soldier


def check(path, gpu):
    path.write_text(json.dumps(profile))
    air = Air()
    air.save_path = path
    root = boot(air)
    resize(air)
    air.static('Root', 'DEBUG', 0)
    air.call(387, air.globals['SH'][1])
    gpu.connect(air)
    now = air.clock_ns()
    air.clock_ns = lambda: now
    for _ in range(512):
        if not air.pending_io and air.timeouts:
            now = max(now, air.timeouts[0][0])
        if not pump(air):
            break
    if air.pending_swf:
        load_soldier(air)
    tick = air._display('flash.events.Event')
    pointer = Pointer(air, air.get(root, 'main'))
    notices = []
    pointer.offline = notices.append

    def wait(frames):
        nonlocal now
        for _ in range(frames):
            now += 1_000_000_000 // 30
            for _ in range(8):
                if not pump(air):
                    break
            air.fire('enterFrame', tick)
            gpu.render()
            if air.failures:
                raise AssertionError(air.failures[-1])

    def tap(name, x, y, frames):
        target = pointer.hit(x, y)
        assert target and air.string(air.get(target, 'mName')) == name, name
        pointer.send(207, x, y)
        pointer.send(208, x, y)
        wait(frames)

    def select(index):
        chain = air.get(scene, 'curChain')
        air.set(chain, 'mY', air.call(1446, chain, index))
        air.set(chain, 'moveToSel', index)
        air.set(chain, 'selectNum', index)
        wait(15)
        assert air.get(chain, 'selectNum') == index

    def snapshot():
        return (air.static('SD', 'gold'), path.read_bytes(),
                air.export_atom(air.static('SD', 'owned') | 1),
                air.export_atom(air.static('SD', 'equipped') | 1))

    wait(45)
    tap('campaign', 70, 110, 55)
    scene, = [q for q, (name, _) in air.obj.items()
              if name == 'Scene_Armory' and air.get(q, 'mParent')]
    for kind, x in [('gun', 502), ('char', 454), ('map', 310), ('shop', 694)]:
        tap('but' + kind, x, 22, 35)
        chain = air.get(scene, 'curChain')
        assert air.string(air.get(chain, 'type')) == kind
        count = len(air.vectors[air.get(chain, 'items')])
        for index in (range(count) if kind == 'shop' else [count - 1]):
            select(index)
            before = snapshot()
            tap('buy', 800, 600, 3)
            assert notices == ['shop' if kind == 'shop' else 'soon'], (kind, notices)
            notices.clear()
            assert snapshot() == before
            print('Unavailable entry left inventory unchanged:', kind, index)

    tap('butgun', 502, 22, 35)
    select(1)
    before = snapshot()
    tap('buy', 800, 600, 20)
    gold, _, owned, equipped = snapshot()
    assert gold < before[0] and owned['gun'] == [0, 1] and equipped['gun'] == 1
    assert not notices
    print('Local purchase and automatic equip passed')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        renderer = Metal()
        try:
            check(Path(folder) / 'progress.json', renderer)
        finally:
            renderer.close()
