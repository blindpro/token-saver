import random
from dataclasses import dataclass, field

from .world import load_rooms

MONSTERS = {"rat": 2, "goblin": 4}


@dataclass
class Player:
    hp: int = 10
    room: str = "start"
    log: list[str] = field(default_factory=list)


class Game:
    def __init__(self, seed: int = 0):
        self.rooms = load_rooms()
        self.rng = random.Random(seed)
        self.player = Player()
        self.won = False

    def command(self, text: str) -> str:
        words = text.strip().lower().split()
        if not words:
            return "Say something."
        verb, args = words[0], words[1:]
        if verb == "look":
            return self.rooms[self.player.room]["text"]
        if verb == "go" and args:
            return self._go(args[0])
        if verb == "hp":
            return f"HP: {self.player.hp}"
        return f"Unknown command: {verb}"

    def _go(self, direction: str) -> str:
        exits = self.rooms[self.player.room]["exits"]
        if direction not in exits:
            return "You can't go that way."
        self.player.room = exits[direction]
        room = self.rooms[self.player.room]
        out = [room["text"]]
        monster = room.get("monster")
        if monster:
            damage = self.rng.randint(1, MONSTERS[monster])
            self.player.hp -= damage
            out.append(f"A {monster} bites you for {damage}.")
        if room.get("goal"):
            self.won = True
        return " ".join(out)
