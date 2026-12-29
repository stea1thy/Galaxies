"""
Rules engine shared by every solver.

A puzzle is only a grid size and a list of dots. Nothing in this file (or in any
solver) can see the generator's answer.

Dots use doubled coordinates so that centres, edge midpoints and corners are all
integers: the centre of cell (r, c) is (2r+1, 2c+1).

Sets of cells are stored as bitmasks: bit r*n+c is cell (r, c).
"""


def merge_sort(items, key=lambda x: x):
    """Stable O(n log n) merge sort, used wherever candidates are ordered."""
    if len(items) <= 1:
        return list(items)
    mid = len(items) // 2
    left, right = merge_sort(items[:mid], key), merge_sort(items[mid:], key)
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out + left[i:] + right[j:]


def bits(mask):
    """Yield the cell indices contained in a bitmask."""
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


class Puzzle:
    """Grid size + dots, with the geometry every solver needs."""

    def __init__(self, n, dots):
        self.n = n
        self.dots = [tuple(d) for d in dots]
        self.full = (1 << (n * n)) - 1
        self._not_left = sum(1 << (r * n + c) for r in range(n) for c in range(1, n))
        self._not_right = sum(1 << (r * n + c) for r in range(n) for c in range(n - 1))
        self.mirrors = [[self._mirror(cell, d) for cell in range(n * n)] for d in self.dots]
        self.cores = [self.core_of(d) for d in self.dots]

    def _mirror(self, cell, dot):
        """180-degree rotation of a cell about a dot, or -1 if it leaves the grid."""
        r, c = divmod(cell, self.n)
        mr, mc = dot[0] - r - 1, dot[1] - c - 1
        return mr * self.n + mc if 0 <= mr < self.n and 0 <= mc < self.n else -1

    def core_of(self, dot):
        """The 1, 2 or 4 cells that touch a dot. They always belong to it."""
        rows = {(dot[0] - 1) // 2, dot[0] // 2}
        cols = {(dot[1] - 1) // 2, dot[1] // 2}
        return sum(1 << (r * self.n + c) for r in rows for c in cols)

    def neighbours(self, mask):
        """All cells orthogonally adjacent to the cells in mask."""
        n = self.n
        return ((mask << n) | (mask >> n) | ((mask & self._not_right) << 1)
                | ((mask & self._not_left) >> 1)) & self.full

    def flood(self, seed, allowed):
        """BFS on bitmasks: every cell of `allowed` reachable from seed."""
        seen = frontier = seed & allowed
        while frontier:
            frontier = self.neighbours(frontier) & allowed & ~seen
            seen |= frontier
        return seen

    def distance(self, cell, d):
        r, c = divmod(cell, self.n)
        return abs(2 * r + 1 - self.dots[d][0]) + abs(2 * c + 1 - self.dots[d][1])


class State:
    """
    Partial solution.
      cand[d] : cells that could still belong to dot d
      own[d]  : cells proven (or assumed) to belong to dot d
    """
    __slots__ = ("p", "dots", "universe", "cand", "own")

    def __init__(self, puzzle, dots, universe, cand, own):
        self.p, self.dots, self.universe = puzzle, dots, universe
        self.cand, self.own = cand, own

    @classmethod
    def initial(cls, p):
        cand = [sum(1 << x for x in range(p.n * p.n) if p.mirrors[d][x] >= 0)
                for d in range(len(p.dots))]
        return cls(p, list(range(len(p.dots))), p.full, cand, list(p.cores))

    def copy(self):
        return State(self.p, self.dots, self.universe, self.cand[:], self.own[:])

    def owned(self):
        total = 0
        for d in self.dots:
            total |= self.own[d]
        return total

    def unresolved(self):
        return self.universe & ~self.owned()

    def options(self, cell):
        return [d for d in self.dots if self.cand[d] >> cell & 1]

    def assign(self, cell, d):
        """Give a cell and its mirror image to dot d. Returns the cells added."""
        pair = 1 << cell | 1 << self.p.mirrors[d][cell]
        added = pair & ~self.own[d]
        self.own[d] |= pair
        return added

    def forbid(self, cell, d):
        """Cell cannot belong to d, therefore neither can its mirror image."""
        self.cand[d] &= ~(1 << cell | 1 << self.p.mirrors[d][cell])

    def propagate(self, reach=True, forced=True):
        """
        Apply the rules until nothing changes.
          1. Exclusive : a cell owned by d leaves every other dot's candidates.
          2. Symmetry  : when a cell leaves d, its mirror image leaves d too.
          3. Reach     : cells d cannot reach through its candidates leave d.
          4. Forced    : a cell with one possible dot goes to it, with its mirror image.
        Returns (ok, [(cell, dot), ...]). ok=False means a contradiction.
        """
        p, placed = self.p, []
        changed = True
        while changed:
            changed = False
            owned = 0
            for d in self.dots:
                if owned & self.own[d]:
                    return False, placed            # two dots claim one cell
                owned |= self.own[d]
            once = more = 0
            for d in self.dots:
                old = self.cand[d]
                new = old & ~(owned & ~self.own[d])
                for x in bits(old & ~new):
                    new &= ~(1 << p.mirrors[d][x])
                if reach:
                    new = p.flood(p.cores[d], new)
                if self.own[d] & ~new:
                    return False, placed            # galaxy lost or cut off from a cell
                if new != old:
                    self.cand[d] = new
                    changed = True
                more |= once & new
                once |= new
            if self.universe & ~once:
                return False, placed                # a cell no dot can take
            if forced:
                single = once & ~more
                for d in self.dots:
                    fresh = single & self.cand[d] & ~self.own[d]
                    for x in bits(fresh):
                        fresh |= 1 << p.mirrors[d][x]
                    fresh &= ~self.own[d]
                    if fresh:
                        self.own[d] |= fresh
                        placed += [(x, d) for x in bits(fresh)]
                        changed = True
        return True, placed

    def connected(self):
        return all(self.p.flood(self.p.cores[d], self.own[d]) == self.own[d] for d in self.dots)

    def clusters(self):
        """
        Independent sub-problems. Two undecided cells are linked when some dot
        could take both, so different clusters share no dot and no cell.
        """
        todo, out = self.unresolved(), []
        while todo:
            region, dots, grew = todo & -todo, set(), True
            while grew:
                grew = False
                for d in self.dots:
                    if d not in dots and self.cand[d] & region:
                        dots.add(d)
                        region |= self.cand[d] & todo
                        grew = True
            universe = 0
            for d in dots:
                universe |= self.cand[d]
            out.append(State(self.p, sorted(dots), universe, self.cand[:], self.own[:]))
            todo &= ~region
        return out

    def owner_map(self):
        owner = [-1] * (self.p.n ** 2)
        for d in self.dots:
            for x in bits(self.own[d]):
                owner[x] = d
        return owner
