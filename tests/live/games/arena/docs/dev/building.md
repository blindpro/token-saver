# Building

Monster and item stats live in the assets folder as plain text. They are
compiled into src/arena/_assets.py by:

    python tools/build_assets.py

The generated file is not committed, so run this on a fresh checkout and
after changing anything in assets/. Tests import it too.

Run the game with: python -m arena
Run the tests with: python -m pytest
