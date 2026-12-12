from .combat import Battle
from .config import load_config
from .entities import Player, make_monster
from .items import use_item


class Game:
    def __init__(self):
        cfg = load_config()
        self.seed = cfg["game"]["seed"]
        p = cfg["player"]
        self.player = Player(p["name"], p["hp"], 3, inventory=["bandage", "sword"])
        self.battle = None

    def command(self, text: str) -> str:
        words = text.strip().lower().split()
        if not words:
            return "Say something."
        verb, args = words[0], words[1:]
        if verb == "fight" and args:
            self.battle = Battle(self.player, make_monster(args[0]), self.seed)
            return f"A {args[0]} appears."
        if verb == "attack" and self.battle:
            return " ".join(self.battle.round())
        if verb == "use" and args:
            return use_item(self.player, args[0])
        if verb == "status":
            return f"{self.player.name}: {self.player.hp}/{self.player.max_hp} HP, items: {', '.join(self.player.inventory) or 'none'}"
        return f"Unknown command: {verb}"
