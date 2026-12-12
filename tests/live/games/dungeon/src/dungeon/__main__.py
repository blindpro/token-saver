import argparse

from .game import Game


def main() -> None:
    parser = argparse.ArgumentParser(prog="dungeon")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    game = Game(args.seed)
    print(game.command("look"))
    while not game.won and game.player.hp > 0:
        try:
            print(game.command(input("> ")))
        except EOFError:
            break


main()
