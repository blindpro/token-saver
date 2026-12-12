import json
import os
from pathlib import Path


def data_dir() -> Path:
    value = os.environ.get("DUNGEON_DATA_DIR")
    if not value:
        raise RuntimeError("DUNGEON_DATA_DIR is not set")
    return Path(value)


def load_rooms() -> dict:
    return json.loads((data_dir() / "rooms.json").read_text())
