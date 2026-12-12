from dungeon.game import Game


def test_look():
    assert "cellar" in Game().command("look")


def test_walk_to_vault_wins():
    game = Game(seed=1)
    game.command("go north")
    game.command("go east")
    assert game.won


def test_rat_bites():
    game = Game(seed=1)
    game.command("go north")
    assert game.player.hp < 10
