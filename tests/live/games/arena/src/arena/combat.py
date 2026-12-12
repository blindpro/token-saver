import random

from .entities import Fighter, Player


class Battle:
    def __init__(self, player: Player, monster: Fighter, seed: int = 0):
        self.player = player
        self.monster = monster
        self.rng = random.Random(seed)

    def roll(self, attack: int) -> int:
        return self.rng.randint(1, attack)

    def round(self) -> list[str]:
        log = []
        dmg = self.monster.take_hit(self.roll(self.player.attack))
        log.append(f"You hit the {self.monster.name} for {dmg}.")
        if self.monster.alive:
            dmg = self.player.take_hit(self.roll(self.monster.attack))
            log.append(f"The {self.monster.name} hits you for {dmg}.")
        return log

    @property
    def over(self) -> bool:
        return not (self.player.alive and self.monster.alive)
