"""Optional, session-only campaign assists."""
HEALTH, AMMO, MISSIONS = 1, 2, 4

def parse(value):
    return int(value) if isinstance(value, str) and len(value) == 1 and value in '01234567' else 0

def configure(air, flags, gold):
    air.debug_cheats = parse(flags)
    air.debug_gold = (int(gold) if isinstance(gold, str) and 1 <= len(gold) <= 8
                      and gold.isascii() and gold.isdecimal() else None)

def apply(air, flags):
    if flags & MISSIONS:
        air.static('SD', 'stars', 90)
        # Campaign buttons also check the previous mission's rank.
        levels = air.static("SD", "levels")
        if levels and levels != getattr(air, "_debug_levels", None) and len(air.arrays.get(levels, [])) == 30:
            empty_rank = air.import_atom(0)
            for atom in air.arrays[levels][:-1]:
                level = air.dictionaries.get(atom & ~7)
                if level is not None and level.get("rank") == empty_rank:
                    level["rank"] = air.import_atom(7)
            air._debug_levels = levels
    if not flags & (HEALTH | AMMO):
        return
    player = air.static('Game', 'PLAYER')
    if not player:
        return
    game = air.get(player, 'game')
    if not game or air.get(game, 'destroyed') or air.get(game, 'gameover'):
        return
    if flags & HEALTH:
        hud = air.get(game, 'hud')
        # A single hit in Overpowered can exhaust a normal health bar
        # before the next update. Keep both values on the same scale.
        if hud and air.get(hud, 'hpMax') > 0:
            maximum = max(100000.0, air.get(hud, 'hpMax'))
            air.set(hud, 'hpMax', maximum)
            air.set(hud, 'hpCur', maximum)
    if flags & AMMO:
        maximum = air.get(player, 'maxAmmo')
        if maximum and air.get(player, 'curAmmo') < maximum:
            air.set(player, 'curAmmo', maximum)
