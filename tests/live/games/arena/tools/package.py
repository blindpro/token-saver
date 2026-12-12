"""Build dist/arena-<version>.zip."""
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    init = (ROOT / "src" / "arena" / "__init__.py").read_text()
    version = re.search(r'__version__ = "([^"]+)"', init).group(1)
    if not (ROOT / "src" / "arena" / "_assets.py").exists():
        raise SystemExit("Assets not built. Run python tools/build_assets.py first.")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / f"arena-{version}.zip"
    with zipfile.ZipFile(target, "w") as z:
        for f in (ROOT / "src" / "arena").glob("*.py"):
            z.write(f, f"arena/{f.name}")
        z.write(ROOT / "config" / "example.toml", "config/example.toml")
    print(f"wrote {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
