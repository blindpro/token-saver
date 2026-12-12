# Contributing

The game loads its rooms from JSON files. Both the game and the tests need the
environment variable DUNGEON_DATA_DIR set to the data folder, for example:

    DUNGEON_DATA_DIR=data python -m pytest

Run the game with:

    DUNGEON_DATA_DIR=data python -m dungeon --seed 1
