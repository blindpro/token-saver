from arena.combat import Battle
from arena.entities import Player, make_monster


def test_battle_ends():
    battle = Battle(Player("P", 20, 3), make_monster("slime"), seed=1)
    for _ in range(50):
        if battle.over:
            break
        battle.round()
    assert battle.over
