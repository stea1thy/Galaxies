# Galaxies Backtracking AI

A Python and Pygame version of the Galaxies (Tentai Show) puzzle from Simon Tatham's
collection, with four AI brains. Backtracking is the main one, and you can watch it
guess, hit dead ends and undo.

## Run

The full application requires both `Main.py` and `solver_dp.py`. Check that both files are present before launching. The test and benchmark commands below require their respective scripts.

```bash
pip install -r requirements.txt
python Main.py
```

Use Python 3.10 or newer.

```bash
python -m unittest -v     # tests
python benchmark.py       # the numbers used in the report and slides
```

## Rules

1. Split the grid into regions called galaxies.
2. Every galaxy contains exactly one dot, at its centre.
3. Every galaxy looks the same after a 180 degree turn about its dot.

## Modes

| Mode | What happens |
|---|---|
| Solo play | Draw walls yourself. HINT asks the chosen AI brain for the next wall. |
| Mind vs machine | You and the AI take turns. Correct wall +1, wrong wall -1, finishing a galaxy +3. |
| Watch the AI solve | Replays the search: green = forced cells, yellow = guess, red = dead end. |

## Controls

| Input | Action |
|---|---|
| Left click on an edge | Add or remove a wall |
| Right-drag from a dot to a cell | Note that the cell (and its mirror image) belongs to that dot |
| H, U, S | Hint, undo, stats |
| Space, Right arrow | Pause, single step (watch mode) |
| R, N, Esc | Reset, new puzzle, menu |

## Files

| File | Job |
|---|---|
| `Main.py` | Entry point |
| `app.py` | Window, menu, settings |
| `game.py` | One game: input, turns, visualizer, stats, drawing |
| `board.py`, `cell.py` | Walls, undo, notes, rule-based win check |
| `rules.py` | Symmetry, flood fill and the four deduction rules |
| `solver_base.py` | Interface shared by the solvers |
| `solver_backtrack.py` | Backtracking (main algorithm) |
| `ai_solver.py`, `solver_dnc.py`, `solver_dp.py` | Greedy, Divide & Conquer, Dynamic Programming |
| `generator.py` | Makes puzzles and proves each has one solution |
| `test_galaxies.py`, `benchmark.py` | Tests and measurements |

Solvers receive only the grid size and the dots, never the generator's answer.

## Known limits

- Greedy cannot undo a wrong guess, so it often gets stuck on Hard.
- DP stops when its table grows too large, which happens on some Hard 10x10 boards.
- D&C guesses if its deductions run out, so unlike backtracking it has no guarantee.
