"""Run a fresh offscreen Metal campaign through defeat and replay."""
import os
from preview import run

DOWN, UP, MOVE = 207, 208, 209


def test_replay():
    defeated = restarted = initial_y = None

    def step(frame, pointer):
        nonlocal defeated, restarted, initial_y
        air = pointer.air
        if air.failures:
            raise AssertionError((frame, air.failures[-1]))

        def objects(kind):
            return [q for q, (name, _) in air.obj.items() if name == kind]

        def tap(x, y):
            pointer.send(DOWN, x, y)
            if not pointer.down:
                raise AssertionError(f"No target at frame {frame}")
            pointer.send(UP, x, y)

        if frame == 0:
            air.random.seed(0)
        elif frame == 510:
            home, = objects('Scene_Home')
            pointer.send(DOWN, 118, 168)
            assert pointer.down == air.get(home, 'campaign')
            pointer.send(MOVE, 900, 650)
            pointer.send(UP, 900, 650)
            assert not pointer.down
            tap(118, 168)
        elif frame == 570:
            armory, = objects('Scene_Armory')
            assert air.get(armory, 'mParent')
            tap(852, 590)
        elif frame == 720:
            tap(783, 250)  # Dismiss the jump tutorial.
        elif frame == 754:
            player, = objects('Player')
            initial_y = air.get(player, 'mY')
        elif frame == 755:
            pointer.send(DOWN, 190, 620)
        elif frame == 765:
            pointer.send(UP, 190, 620)
        elif frame == 772:
            player, = objects('Player')
            assert air.get(player, 'mY') < initial_y, 'Jump failed'
        elif frame == 802:
            pointer.send(DOWN, 805, 650)
        elif frame in (804, 812):
            player, = objects('Player')
            if frame == 812:
                pointer.send(UP, 805, 650)
            assert air.get(player, 'shootTouch') == int(frame == 804)

        if frame < 850 or frame % 50:
            return
        games = [g for g in objects('Game') if air.get(g, 'mParent') == pointer.main]
        if not games:
            return
        game, = games
        if defeated is not None:
            if game != defeated and restarted is None and air.get(game, 'player'):
                restarted = game
                print('Replay ready', frame, 'heap', air.cursor)
            return
        if air.get(game, 'paused') and pointer.hit(783, 250):
            tap(783, 250)
        if air.get(game, 'gameover'):
            button = pointer.hit(740, 500)
            if button and air.string(air.get(button, 'mName')) == 'replay':
                defeated = game
                print('Defeat', frame, 'heap', air.cursor)
                tap(740, 500)

    from unittest.mock import patch
    with patch.dict(os.environ, SFHE_CHEATS='0', SFHE_GOLD=''):
        run(2350, automatic=True, window=False, on_frame=step, save=False, sound=False)
    if restarted is None:
        raise AssertionError('No playable mission after defeat and replay')


if __name__ == '__main__':
    test_replay()
