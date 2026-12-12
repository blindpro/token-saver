from arena.entities import Player
from arena.items import use_item


def test_bandage_heals_up_to_max():
    p = Player("P", 20, 3, inventory=["bandage"])
    p.hp = 19
    assert use_item(p, "bandage") == "You heal 1."
    assert p.hp == 20 and p.inventory == []


def test_sword_raises_attack():
    p = Player("P", 20, 3, inventory=["sword"])
    use_item(p, "sword")
    assert p.attack == 5
