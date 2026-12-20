# Puzzle Book Generator

A Django app that makes print-ready sudoku books. On the panel you choose a level (Easy, Medium or Hard) and how many puzzles you want, then click **Generate book**. A Celery worker builds the book in the background, the page shows its progress live, and when it is done you download a 6×9 inch PDF.

Every puzzle in a book is **proven** to have exactly one solution, and every puzzle is **graded by the solving techniques a person needs**, not by how many squares are empty.

## Run it

```bash
docker compose up
```

Then open http://localhost:8000.

Compose starts four containers:

| Service  | What it does |
|----------|--------------|
| `web`    | Django served by gunicorn. Runs the database migrations on start. |
| `worker` | Celery worker that generates the puzzles and renders the PDF. |
| `redis`  | Task queue (the Celery broker). |
| `db`     | PostgreSQL. Book records and progress live here. |

Finished PDFs go in the `media` volume, which `web` and `worker` share. The defaults work as they are. To change the secret key or the allowed hosts, copy `.env.example` to `.env` and edit it.

Run the tests inside the container:

```bash
docker compose run --rm web pytest
```

### Without Docker

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
python manage.py migrate
celery -A config worker -l info            # terminal 1 (needs Redis 6.2+ on localhost:6379)
python manage.py runserver                 # terminal 2
pytest                                     # tests
```

If you have no Redis, Celery can use folders as its queue instead:

```bash
CELERY_BROKER_URL=filesystem:// celery -A config worker -l info --pool=solo
CELERY_BROKER_URL=filesystem:// python manage.py runserver
```

On Windows this also needs `pip install pywin32`, and the worker needs `--pool=solo`.

## How it works

```
panel (form) ──POST──> Book row (queued) ──delay()──> Redis ──> Celery worker
     ▲                                                          │
     └── polls /books/<id>/status/ every second <── progress ───┘
                                                     generate N puzzles
                                                     render PDF -> media/
```

| Part | File | Job |
|------|------|-----|
| Grid helpers | `sudoku/grid.py` | 81-cell list, rows/columns/boxes, peers, candidate bitmasks |
| Exact solver | `sudoku/solver.py` | Backtracking search that **counts** solutions (stops at 2) |
| Human-style grader | `sudoku/logic.py` | Solves the way a person does and records which techniques it needed |
| Generator | `sudoku/generator.py` | Digs a puzzle out of a full grid, keeping it unique and on-level |
| PDF | `books/pdf.py` | ReportLab: title, how-to-play, one puzzle per page, solutions at the back |
| Background task | `books/tasks.py` | Generates the book, stores progress in the `Book` row, saves the PDF |
| Panel | `books/views.py`, `books/templates/books/panel.html` | Form, book list, live progress, download |

### Proof that each puzzle has exactly one solution

`count_solutions(grid, limit=2)` in `sudoku/solver.py` is an exhaustive backtracking search. It keeps a bitmask of the digits already used in each row, column and box, and always branches on the empty cell with the fewest candidates. It doesn't stop at the first solution: it **keeps searching for a second one** and only stops once it finds two or has tried every possibility.

- Result `1`: the search covered every possibility and found exactly one solution. That is the proof.
- Result `2`: the puzzle is ambiguous and is rejected.
- Result `0`: the givens contradict each other.

The generator runs this check after **every** removal while digging. It runs it again on the finished puzzle and stores the result in `Puzzle.solutions_found`. The tests check it once more, independently, for every generated puzzle.

### How puzzles are generated

1. Fill a random complete grid. This is the solution.
2. Visit the cells in random order, two at a time: a cell and its mirror (`i` and `80 - i`). This gives the classic 180° symmetric look. Blank the pair and keep the change only if:
   - the exact solver still finds exactly one solution, **and**
   - the human-style grader can still solve it with techniques **up to** the chosen level.

   Otherwise put the pair back.
3. Grade the finished puzzle. Keep it only if its hardest required technique is **exactly** the chosen level, so a Hard puzzle really needs a Hard technique. Otherwise start again with a new grid.

Each book has a random `seed`, stored on the row, so a book can be regenerated exactly. Within a book, puzzles are sorted from easiest to hardest score.

## How difficulty is measured

The number of empty cells is a poor measure of difficulty. A puzzle with many blanks can fall apart with simple steps, while a puzzle with more givens can need an advanced pattern. Our own data shows this: Hard puzzles have **26–34** givens, the same range as Medium (**26–30**), yet every Hard puzzle needs X-Wing or XY-Wing.

Instead, `sudoku/logic.py` solves each puzzle **the way a person would**:
- It never guesses.
- It keeps the candidate digits for each cell.
- At each step it applies the simplest technique that makes progress, then starts again from the simplest.

The techniques, grouped into tiers:

| Tier → Level | Technique | Weight per use |
|---|---|---|
| 0 → **Easy** | Naked single (cell has one candidate) | 1 |
| | Hidden single (digit fits only one place in a unit) | 2 |
| 1 → **Medium** | Pointing (candidates in a box line up, clear the rest of the row/column) | 6 |
| | Claiming / box-line reduction | 6 |
| | Naked pair / triple | 8 / 12 |
| | Hidden pair / triple | 10 / 14 |
| 2 → **Hard** | X-Wing | 25 |
| | XY-Wing | 30 |
| | Swordfish | 35 |

Difficulty is measured in two ways:

1. **Level = the hardest tier the puzzle needs.** This is the main measure.
   - Easy: singles only.
   - Medium: needs at least one tier-1 technique and no tier-2 technique.
   - Hard: needs at least one tier-2 technique.

   The generator checks it from both sides: the puzzle must be solvable with its tier, and must **not** be solvable with only the tiers below it. A tier counts as needed only when the simplest-first solver could not progress without it.
2. **Score = the sum of weight × number of uses.** This ranks puzzles within a level. A puzzle that needs five pairs is harder than one that needs a single pointing move. The score is printed on each puzzle page, and the book runs from easiest to hardest.

Puzzles that need more than these techniques (chains, forcing nets, guessing) are never produced, because the grader reports them as "stuck". For example, Arto Inkala's well-known "world's hardest sudoku" is unique, but the grader can't solve it, so it would never be called Hard. This keeps every Hard puzzle solvable by logic.

Minimum givens per level (34 / 26 / 22) are a floor that keeps Easy books feeling easy. They don't decide the level.

### Measured on 20 puzzles per level (seeds 5000–5019, this laptop)

| Level | Givens (min / avg / max) | Score (min / avg / max) | Hardest technique needed | Time per puzzle (median / max) |
|---|---|---|---|---|
| Easy | 34 / 34.2 / 35 | 46 / 49 / 60 | Naked single 13, Hidden single 7 | 0.01 s / 0.02 s |
| Medium | 26 / 27.4 / 30 | 64 / 92 / 165 | Pointing 13, Naked pair 5, Naked triple 1, Hidden pair 1 | 0.24 s / 0.96 s |
| Hard | 26 / 28.6 / 34 | 92 / 128 / 179 | XY-Wing 19, X-Wing 1 | 0.56 s / 2.2 s |

A 30-puzzle Hard book took 25–40 s on this laptop. Medium and Easy books are faster.

## The PDF

- **Trim size:** 6 × 9 in (432 × 648 pt). This is a standard paperback size for print-on-demand.
- **Margins:** mirrored for binding.
  - Inside (spine): 0.75 in. Outside: 0.5 in. Top: 0.6 in. Bottom: 0.75 in.
  - Odd (right-hand) pages put the wide margin on the left, even pages on the right.
- **Page order:**
  1. Title page.
  2. How to play.
  3. One puzzle per page, each with its number, level and difficulty score.
  4. Solutions at the back, six per page, starting on a right-hand page (a blank page is added when needed). In the solutions, the original givens are bold and the filled-in digits grey.
- **Page numbers:** centred at the bottom of every page after the title.
- **Fonts:** Bitstream Vera, embedded in the file. Print services reject PDFs with non-embedded fonts. The canvas starts with the embedded font, so it doesn't fall back to an un-embedded Helvetica.

## Tests

```bash
pytest
```

The suite has 36 tests and runs in about 10–40 s, depending on the machine.

| File | Checks |
|---|---|
| `tests/test_solver.py` | Solves the Wikipedia example and the Inkala puzzle. Counts 2 solutions for an empty grid and for a grid with two digits removed entirely (they can be swapped). Counts 0 when the givens conflict. Random full grids are valid. |
| `tests/test_logic.py` | A singles-only puzzle grades Easy. The grader gets stuck instead of guessing. Hard puzzles can't be solved without tier 2, and Medium puzzles can't be solved without tier 1. |
| `tests/test_generator.py` | **Every generated puzzle has exactly one solution.** Solutions are valid and agree with the givens. Each puzzle is at its level, respects the minimum givens and is symmetric. Average score rises Easy < Medium < Hard. The same seed gives the same puzzle. |
| `tests/test_pdf.py` | Every page is 432 × 648 pt. Page order is right and solutions start on a right-hand page. Page numbers are printed. All fonts are embedded. |
| `tests/test_panel.py` | Full flow through Django with Celery running inline: POST the form, the book is generated, the status JSON is right, the PDF downloads. Bad quantity or level is rejected. The PDF isn't served before it's ready. A book is marked failed if the queue is down. |

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `DJANGO_SECRET_KEY` | dev value | Set a real one in production |
| `DJANGO_DEBUG` | `1` locally, `0` in compose | |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | |
| `POSTGRES_HOST` (+ `_DB`, `_USER`, `_PASSWORD`, `_PORT`) | unset → SQLite | |
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` | `filesystem://` also works for local use |
| `MEDIA_ROOT` | `./media` | Where PDFs are written |

A book can have at most 200 puzzles (`MAX_PUZZLES_PER_BOOK`).

## Limits

- Hard means "needs X-Wing / XY-Wing / Swordfish". Tougher techniques (chains, uniqueness rectangles) are deliberately left out, so nothing harder than Hard is ever produced.
- Generation is CPU-bound and runs one book per worker process. More books at once need more worker concurrency (`--concurrency` in `docker-compose.yml`).
- No user accounts. Anyone who can open the panel sees all books.
