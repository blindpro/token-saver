from dataclasses import dataclass, field

from .assets import ITEMS, MONSTERS


@dataclass
class Fighter:
    name: str
    hp: int
    attack: int
    max_hp: int = 0

    def __post_init__(self):
        self.max_hp = self.max_hp or self.hp

    @property
    def alive(self) -> bool:
        return self.hp > 0

    def take_hit(self, damage: int) -> int:
        self.hp = max(0, self.hp - damage)
        return damage


@dataclass
class Player(Fighter):
    inventory: list[str] = field(default_factory=list)


def make_monster(name: str) -> Fighter:
    stats = MONSTERS[name]
    return Fighter(name, stats["hp"], stats["attack"])


def item_stats(name: str) -> dict:
    return ITEMS[name]
