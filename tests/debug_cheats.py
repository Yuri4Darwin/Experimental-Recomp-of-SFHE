"""Debug assists must be independent and never save campaign progress."""
from pathlib import Path
from tempfile import TemporaryDirectory
from host import Air
from cheats import apply, parse

assert [parse(v) for v in (None, '', '0', '8', '-1', 'x', '7')] == [0,0,0,0,0,0,7]
a = Air()
hud = a.new('Hud', hpMax=100, hpCur=10)
game = a.new('Game', hud=hud)
player = a.new('Player', game=game, curAmmo=2, maxAmmo=30)
a.static('Game', 'PLAYER', player)
a.static('SD', 'stars', 2)
apply(a, 0)
assert a.get(hud, 'hpCur') == 10 and a.get(player, 'curAmmo') == 2
apply(a, 1)
assert a.get(hud, 'hpCur') == a.get(hud, 'hpMax') == 100000 and a.get(player, 'curAmmo') == 2
a.set(hud, 'hpCur', 8)
apply(a, 2)
assert a.get(hud, 'hpCur') == 8 and a.get(player, 'curAmmo') == 30
assert a.static('SD', 'stars') == 2
levels = a.import_atom([{'rank': 1}] + [{'rank': 0} for _ in range(29)])
a.static('SD', 'levels', levels & ~7)
apply(a, 4)
ranks = [level['rank'] for level in a.export_atom(levels)]
assert ranks == [1] + [7] * 28 + [0]
assert a.static('SD', 'stars') == 90
with TemporaryDirectory() as folder:
    a.save_path = Path(folder) / 'progress.json'
    a.save_path.write_bytes(b'original')
    a.save_data_by_id[game] = a.import_atom({'stars': 90}) & ~7
    a.debug_cheats = 1
    a.flush_save(game)
    assert a.save_path.read_bytes() == b'original'
    assert a.session_snapshot['stars'] == 90
print('Debug controls and save isolation passed')
