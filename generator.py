"""
Puzzle generator.

Easy         : recursive rectangle splitting (divide & conquer).
Medium, Hard : free symmetric shapes grown around random dots.
Every puzzle is accepted only if the backtracking solver proves that it has
exactly one solution.
"""
import random
from rules import Puzzle, bits
from solver_backtrack import BacktrackingSolver


def rectangle_dots(n, rng):
    """Split the grid into rectangles; the centre of each one is a dot."""
    def split(r, c, h, w):
        if h * w <= 2 or (h * w <= max(6, n) and rng.random() < 0.45):
            return [(2 * r + h, 2 * c + w)]
        if w > h or (w == h and rng.random() < 0.5):
            k = rng.randint(1, w - 1)
            return split(r, c, h, k) + split(r, c + k, h, w - k)
        k = rng.randint(1, h - 1)
        return split(r, c, k, w) + split(r + k, c, h - k, w)
    return split(0, 0, n, n)


def free_dots(n, rng):
    """Grow random 180-degree symmetric regions until the grid is full."""
    helper = Puzzle(n, [])
    free, dots = helper.full, []
    spots = [(a, b) for a in range(1, 2 * n) for b in range(1, 2 * n)]
    rng.shuffle(spots)
    for dot in spots:
        core = helper.core_of(dot)
        if core & ~free:
            continue
        region, target = core, rng.randint(3, 2 * n)
        while bin(region).count("1") < target:
            ring = [x for x in bits(helper.neighbours(region) & free & ~region)
                    if helper._mirror(x, dot) >= 0 and free >> helper._mirror(x, dot) & 1]
            if not ring:
                break
            x = rng.choice(ring)
            region |= 1 << x | 1 << helper._mirror(x, dot)
        if region == core and core.bit_count() == 1 and rng.random() < 0.5:
            continue
        free &= ~region
        dots.append(dot)
    dots += [(2 * (x // n) + 1, 2 * (x % n) + 1) for x in bits(free)]
    return dots


def generate(n=7, difficulty="Easy", rng=None, pool=300):
    """
    Return a Puzzle with exactly one solution. Easy and Medium take the first
    one found; Hard keeps the one that needs the most guesses out of `pool`.
    """
    rng = rng or random.Random()
    best, best_guesses, found = None, -1, 0
    while True:
        dots = rectangle_dots(n, rng) if difficulty == "Easy" else free_dots(n, rng)
        if not n - 1 <= len(dots) <= n * n // 3:
            continue
        puzzle = Puzzle(n, sorted(dots))
        solver = BacktrackingSolver(node_limit=3000)
        solver.solve(puzzle)
        if solver.hit_limit or solver.stats["solutions"] != 1:
            continue
        if difficulty != "Hard":
            return puzzle
        found += 1
        if solver.stats["guesses"] > best_guesses:
            best, best_guesses = puzzle, solver.stats["guesses"]
        if found == pool:
            return best
