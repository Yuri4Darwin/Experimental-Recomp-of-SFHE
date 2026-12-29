"""Exercise a single campaign level on Metal using an isolated test profile."""
import argparse
import json
from pathlib import Path
import tempfile

# Resolve the input before host initialization changes the working directory.
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mission', type=int, choices=range(1, 31))
parser.add_argument('profile', type=Path, help='Local test save past the intro')
parser.add_argument('--seed', type=int, default=0)
parser.add_argument('--gear', action='store_true', help='Use a late-game loadout')
parser.add_argument('--cheats', action='store_true', help='Exercise all three launcher assists')
opts = parser.parse_args()
profile = json.loads(opts.profile.read_text(encoding='utf-8'))

import cheats
from host import Air
from metal import Metal
from pointer_air import Pointer
from preview import pump
from run import boot, resize
from swf_air import load_soldier


def run(path, gpu):
    index = opts.mission - 1
    # Prepare a fixture without changing the source save or the player mid-run.
    if not opts.cheats:
        profile['stars'] = 90
    profile['sawCutscene'] = True
    if not opts.cheats:
        for level in profile['levels'][:index]:
            level.update(rank=7, time=700, kills=10)
    profile['levels'][index].update(rank=0, time=0, kills=0)
    if opts.gear:
        profile['owned']['gun'] = [0, 30]
        profile['equipped']['gun'] = 30
        profile['upgrades'].update(health=5, critical=5, reload=5, bonus=5, total=20)
    path.write_text(json.dumps(profile), encoding='utf-8')
    air = Air()
    air.save_path = path
    air.debug_cheats = 7 if opts.cheats else 0
    original = path.read_bytes()
    air.random.seed(opts.seed)
    root = boot(air)
    resize(air)
    air.static('Root', 'DEBUG', 0)
    air.call(387, air.globals['SH'][1])
    gpu.connect(air)
    now = air.clock_ns()
    air.clock_ns = lambda: now
    for _ in range(512):
        if not air.pending_io and not air.timeouts:
            break
        if not air.pending_io:
            now = max(now, air.timeouts[0][0])
        pump(air)
    if air.pending_io or air.timeouts:
        raise RuntimeError('Loader did not finish')
    if air.pending_swf:
        load_soldier(air)
    tick = air._display('flash.events.Event')
    pointer = Pointer(air, air.get(root, 'main'))

    def tap(x, y, name):
        button = pointer.hit(x, y)
        if not button or air.string(air.get(button, 'mName')) != name:
            raise RuntimeError(f'Expected button {name}')
        pointer.send(207, x, y)
        pointer.send(208, x, y)

    game = held = 0
    firing = False
    start = now
    for frame in range(4200):
        now = start + (frame + 1) * 1_000_000_000 // 30
        if opts.cheats:
            cheats.apply(air, air.debug_cheats)
            if frame % 60 == 0 and path.read_bytes() != original:
                raise AssertionError('Debug session modified the profile')
        if frame == 40:
            tap(118, 168, 'campaign')
        if frame == 86:
            scene = next(q for q, (kind, _) in air.obj.items() if kind == 'Scene_Armory')
            chain = air.get(scene, 'curChain')
            air.set(chain, 'mY', air.call(1446, chain, index))
            air.set(chain, 'moveToSel', index)
            air.set(chain, 'selectNum', index)
        if frame == 160:
            if air.static('Stats_Maps', 'num') != index:
                raise RuntimeError('Wrong mission selected')
            print(opts.mission, air.string(air.static('Stats_Maps', 'title')), flush=True)
            tap(852, 590, 'buy')
        if not game and frame >= 250 and frame % 10 == 0:
            game = next((q for q, (kind, _) in air.obj.items()
                         if kind == 'Game' and air.get(q, 'player')), 0)
            if frame >= 480 or air.static('Stats_Maps', 'num') != index:
                raise RuntimeError('Mission failed to start')
        if game:
            if air.get(game, 'completed'):
                print('COMPLETE', opts.mission, frame)
                return
            if air.get(game, 'gameover'):
                print('DEFEAT', opts.mission, frame)
                raise SystemExit(3)
            player = air.get(game, 'player')
            building = air.get(player, 'curBuilding')
            if air.get(game, 'paused'):
                if frame % 8 == 0:
                    button = pointer.hit(783, 250)
                    if button and air.string(air.get(button, 'mName')) == 'tutclose':
                        tap(783, 250, 'tutclose')
            elif held:
                if frame >= held:
                    pointer.send(208, 190, 620)
                    held = 0
            elif air.get(player, 'takingCover'):
                if (air.get(player, 'allowLeaveCover') and frame % 8 == 0) or frame % 90 == 0:
                    if firing:
                        pointer.send(208, 840, 600)
                        firing = False
                    pointer.send(207, 190, 620)
                    held = frame + 8
                elif firing and frame % 18 == 0:
                    pointer.send(208, 840, 600)
                    firing = False
                elif not firing:
                    pointer.send(207, 840, 600)
                    firing = True
            elif (building and not air.get(player, 'jumping') and not air.get(player, 'falling')
                  and air.get(building, 'mX') + air.get(building, '_width') - air.get(player, 'mX') < 65):
                if firing:
                    pointer.send(208, 840, 600)
                    firing = False
                pointer.send(207, 190, 620)
                held = frame + 24
            elif frame > 280:
                if firing and frame % 50 == 0:
                    pointer.send(208, 840, 600)
                    firing = False
                elif not firing:
                    pointer.send(207, 840, 600)
                    firing = True
        for _ in range(8):
            if not pump(air):
                break
        air.fire('enterFrame', tick)
        gpu.render()
        if air.failures:
            raise RuntimeError(air.failures[-1])
    raise TimeoutError('No result after 4200 frames')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        renderer = Metal()
        try:
            run(Path(directory) / 'progress.json', renderer)
        finally:
            renderer.close()
