import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_config() -> dict:
    path = Path(os.environ.get("ARENA_CONFIG", ROOT / "config" / "local.toml"))
    if not path.exists():
        raise FileNotFoundError(f"No config at {path}. See docs/dev/setup.md.")
    return tomllib.loads(path.read_text())
