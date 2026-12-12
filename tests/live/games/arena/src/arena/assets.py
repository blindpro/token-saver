try:
    from ._assets import ITEMS, MONSTERS
except ImportError as e:  # pragma: no cover
    raise ImportError("Assets are not built. See docs/dev/building.md.") from e

__all__ = ["ITEMS", "MONSTERS"]
