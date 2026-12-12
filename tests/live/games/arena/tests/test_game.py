from arena.game import Game


def test_status():
    assert "Hero: 20/20 HP" in Game().command("status")
