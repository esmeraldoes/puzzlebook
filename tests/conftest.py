import random

import pytest

from sudoku.generator import generate

# How many puzzles per level the generator tests check. Hard puzzles take a
# few seconds each, so the suite stays quick while still covering every level.
SAMPLES = {"easy": 8, "medium": 6, "hard": 4}


@pytest.fixture(scope="session")
def generated():
    """Puzzles from fixed seeds, made once and shared by the generator tests."""
    return {level: [generate(level, random.Random(1000 + n)) for n in range(count)]
            for level, count in SAMPLES.items()}
