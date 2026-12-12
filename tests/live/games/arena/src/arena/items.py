from .entities import Player, item_stats


def use_item(player: Player, name: str) -> str:
    if name not in player.inventory:
        return f"You have no {name}."
    stats = item_stats(name)
    if stats["kind"] == "heal":
        before = player.hp
        player.hp = min(player.max_hp, player.hp + stats["amount"])
        message = f"You heal {player.hp - before}."
    elif stats["kind"] == "attack":
        player.attack += stats["amount"]
        message = f"Your attack rises to {player.attack}."
    else:
        return f"Nothing happens."
    player.inventory.remove(name)
    return message
