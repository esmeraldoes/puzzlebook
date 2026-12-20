"""Human-style solver used to measure difficulty.

It keeps pencil marks (candidates) for every empty cell and repeatedly applies
the simplest technique that makes progress, the way a person would. The
techniques it needed, and how often, are the difficulty measure:

  tier 0 (Easy)    naked single, hidden single
  tier 1 (Medium)  pointing, claiming (box/line), naked pair/triple, hidden pair/triple
  tier 2 (Hard)    X-Wing, XY-Wing, Swordfish

A puzzle's tier is the hardest technique it *needed*: the solver only reaches
for a harder technique when every easier one is stuck.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

from .grid import ALL_CANDIDATES, BOXES, COLS, PEERS, ROWS, UNITS, Grid, bits, box_of, col_of, row_of


@dataclass(frozen=True)
class Technique:
    name: str
    tier: int
    weight: float  # points per use, for the difficulty score


NAKED_SINGLE = Technique("Naked single", 0, 1)
HIDDEN_SINGLE = Technique("Hidden single", 0, 2)
POINTING = Technique("Pointing", 1, 6)
CLAIMING = Technique("Claiming", 1, 6)
NAKED_PAIR = Technique("Naked pair", 1, 8)
HIDDEN_PAIR = Technique("Hidden pair", 1, 10)
NAKED_TRIPLE = Technique("Naked triple", 1, 12)
HIDDEN_TRIPLE = Technique("Hidden triple", 1, 14)
X_WING = Technique("X-Wing", 2, 25)
XY_WING = Technique("XY-Wing", 2, 30)
SWORDFISH = Technique("Swordfish", 2, 35)

TIER_NAMES = {0: "easy", 1: "medium", 2: "hard"}


@dataclass
class Grade:
    solved: bool
    tier: int  # hardest tier used; -1 if no technique was needed
    score: float
    uses: Counter = field(default_factory=Counter)  # technique name -> times used
    stuck_at: Grid | None = None  # board when the solver gave up

    @property
    def level(self) -> str | None:
        return TIER_NAMES.get(max(self.tier, 0)) if self.solved else None

    @property
    def hardest(self) -> str:
        return max(self.uses, key=lambda n: _BY_NAME[n].weight) if self.uses else "-"


class _Board:
    def __init__(self, grid: Grid):
        self.values = grid[:]
        self.cands = [0] * 81
        for i in range(81):
            if not self.values[i]:
                used = 0
                for j in PEERS[i]:
                    if self.values[j]:
                        used |= 1 << self.values[j]
                self.cands[i] = ALL_CANDIDATES & ~used

    def place(self, i: int, d: int) -> None:
        self.values[i] = d
        self.cands[i] = 0
        bit = ~(1 << d)
        for j in PEERS[i]:
            self.cands[j] &= bit

    def eliminate(self, cells, d: int) -> bool:
        changed = False
        bit = 1 << d
        for j in cells:
            if self.cands[j] & bit:
                self.cands[j] &= ~bit
                changed = True
        return changed

    def solved(self) -> bool:
        return all(self.values)

    def broken(self) -> bool:
        return any(not v and not c for v, c in zip(self.values, self.cands))


# --- tier 0 -------------------------------------------------------------------

def _naked_single(b: _Board) -> bool:
    for i in range(81):
        c = b.cands[i]
        if c and c & (c - 1) == 0:  # exactly one bit set
            b.place(i, c.bit_length() - 1)
            return True
    return False


def _hidden_single(b: _Board) -> bool:
    for unit in UNITS:
        for d in range(1, 10):
            spots = [i for i in unit if b.cands[i] >> d & 1]
            if len(spots) == 1:
                b.place(spots[0], d)
                return True
    return False


# --- tier 1 -------------------------------------------------------------------

def _pointing(b: _Board) -> bool:
    """A digit's spots in a box all lie in one row/column: remove it from the rest of that line."""
    for box in BOXES:
        for d in range(1, 10):
            spots = [i for i in box if b.cands[i] >> d & 1]
            if len(spots) < 2:
                continue
            for line_of, lines in ((row_of, ROWS), (col_of, COLS)):
                if len({line_of(i) for i in spots}) == 1:
                    rest = [j for j in lines[line_of(spots[0])] if j not in box]
                    if b.eliminate(rest, d):
                        return True
    return False


def _claiming(b: _Board) -> bool:
    """A digit's spots in a row/column all lie in one box: remove it from the rest of that box."""
    for line in ROWS + COLS:
        for d in range(1, 10):
            spots = [i for i in line if b.cands[i] >> d & 1]
            if len(spots) < 2 or len({box_of(i) for i in spots}) != 1:
                continue
            rest = [j for j in BOXES[box_of(spots[0])] if j not in line]
            if b.eliminate(rest, d):
                return True
    return False


def _naked_subset(b: _Board, size: int) -> bool:
    """`size` cells in a unit that together hold only `size` digits: those digits leave the unit's other cells."""
    for unit in UNITS:
        open_cells = [i for i in unit if b.cands[i] and b.cands[i].bit_count() <= size]
        for group in combinations(open_cells, size):
            union = 0
            for i in group:
                union |= b.cands[i]
            if union.bit_count() != size:
                continue
            others = [j for j in unit if j not in group and b.cands[j]]
            if any(b.eliminate(others, d) for d in bits(union)):
                return True
    return False


def _hidden_subset(b: _Board, size: int) -> bool:
    """`size` digits that fit only in the same `size` cells of a unit: those cells lose all other digits."""
    for unit in UNITS:
        where = {d: [i for i in unit if b.cands[i] >> d & 1] for d in range(1, 10)}
        digits = [d for d, spots in where.items() if 2 <= len(spots) <= size]
        for group in combinations(digits, size):
            cells = {i for d in group for i in where[d]}
            if len(cells) != size:
                continue
            keep = sum(1 << d for d in group)
            changed = False
            for i in cells:
                if b.cands[i] & ~keep:
                    b.cands[i] &= keep
                    changed = True
            if changed:
                return True
    return False


# --- tier 2 -------------------------------------------------------------------

def _fish(b: _Board, size: int) -> bool:
    """X-Wing (size 2) / Swordfish (size 3): a digit confined to the same `size` columns
    in `size` rows (or the other way round) can be removed from those columns elsewhere."""
    for base, cover in ((ROWS, COLS), (COLS, ROWS)):
        pos = (col_of, row_of) if base is ROWS else (row_of, col_of)
        for d in range(1, 10):
            lines = []
            for k, line in enumerate(base):
                spots = {pos[0](i) for i in line if b.cands[i] >> d & 1}
                if 2 <= len(spots) <= size:
                    lines.append((k, spots))
            for group in combinations(lines, size):
                covered = set().union(*(s for _, s in group))
                if len(covered) != size:
                    continue
                base_ids = {k for k, _ in group}
                victims = [i for c in covered for i in cover[c] if pos[1](i) not in base_ids]
                if b.eliminate(victims, d):
                    return True
    return False


def _xy_wing(b: _Board) -> bool:
    """Pivot {x,y} sees pincers {x,z} and {y,z}: one pincer must be z, so any cell
    seeing both pincers can't be z."""
    pairs = [i for i in range(81) if b.cands[i].bit_count() == 2]
    for pivot in pairs:
        x, y = bits(b.cands[pivot])
        wings = [j for j in PEERS[pivot] if b.cands[j].bit_count() == 2 and b.cands[j] != b.cands[pivot]]
        for a, c in combinations(wings, 2):
            ca, cc = b.cands[a], b.cands[c]
            shared_a = ca & b.cands[pivot]
            shared_c = cc & b.cands[pivot]
            if shared_a.bit_count() != 1 or shared_c.bit_count() != 1 or shared_a == shared_c:
                continue
            z_mask = (ca & ~shared_a) & (cc & ~shared_c)
            if z_mask.bit_count() != 1 or z_mask & (1 << x | 1 << y):
                continue
            z = z_mask.bit_length() - 1
            seen_by_both = set(PEERS[a]) & set(PEERS[c]) - {pivot}
            if b.eliminate(seen_by_both, z):
                return True
    return False


STEPS = [
    (NAKED_SINGLE, _naked_single),
    (HIDDEN_SINGLE, _hidden_single),
    (POINTING, _pointing),
    (CLAIMING, _claiming),
    (NAKED_PAIR, lambda b: _naked_subset(b, 2)),
    (HIDDEN_PAIR, lambda b: _hidden_subset(b, 2)),
    (NAKED_TRIPLE, lambda b: _naked_subset(b, 3)),
    (HIDDEN_TRIPLE, lambda b: _hidden_subset(b, 3)),
    (X_WING, lambda b: _fish(b, 2)),
    (XY_WING, _xy_wing),
    (SWORDFISH, lambda b: _fish(b, 3)),
]
_BY_NAME = {t.name: t for t, _ in STEPS}


def grade(grid: Grid, max_tier: int = 2) -> Grade:
    """Solve with techniques up to `max_tier`, simplest first, and report what was needed."""
    board = _Board(grid)
    uses: Counter = Counter()
    tier = -1
    allowed = [(t, fn) for t, fn in STEPS if t.tier <= max_tier]
    while not board.solved():
        for technique, apply in allowed:
            if apply(board):
                uses[technique.name] += 1
                tier = max(tier, technique.tier)
                break
        else:
            return Grade(False, tier, _score(uses), uses, board.values[:])
        if board.broken():
            return Grade(False, tier, _score(uses), uses, board.values[:])
    return Grade(True, tier, _score(uses), uses)


def _score(uses: Counter) -> float:
    return round(sum(_BY_NAME[name].weight * n for name, n in uses.items()), 1)
