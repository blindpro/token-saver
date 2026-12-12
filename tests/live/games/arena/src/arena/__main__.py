from .game import Game


def main() -> None:
    game = Game()
    print("Welcome to the arena. Commands: fight <monster>, attack, use <item>, status.")
    while game.player.alive:
        try:
            print(game.command(input("> ")))
        except EOFError:
            break


main()
