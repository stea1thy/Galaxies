"""
Board: the walls on the grid, undo history and the win check.

A wall is (kind, r, c). ('h', r, c) is the top edge of cell (r, c) and
('v', r, c) is its left edge. The outer border is fixed and never stored.
"""
from cell import Cell
from rules import bits


class Board:
    def __init__(self, puzzle, answer_owner):
        self.puzzle = puzzle
        self.n = puzzle.n
        self.grid = [[Cell(r, c) for c in range(self.n)] for r in range(self.n)]
        self.walls = set()
        self.history = []
        self.game_over = False
        self.winner = None
        self.answer, _ = self.walls_from_owner(answer_owner)

    # -- geometry ----------------------------------------------------------
    def all_walls(self):
        n = self.n
        return [('h', r, c) for r in range(1, n) for c in range(n)] + \
               [('v', r, c) for r in range(n) for c in range(1, n)]

    def cells_beside(self, wall):
        kind, r, c = wall
        here = r * self.n + c
        return (here - self.n, here) if kind == 'h' else (here - 1, here)

    def hits_dot(self, wall):
        """A wall may never cut through a dot."""
        a, b = self.cells_beside(wall)
        return any(core >> a & 1 and core >> b & 1 for core in self.puzzle.cores)

    def walls_from_owner(self, owner):
        """(walls between different galaxies, edges inside one galaxy)."""
        between, inside = set(), set()
        for wall in self.all_walls():
            a, b = (owner[x] for x in self.cells_beside(wall))
            if a >= 0 and b >= 0:
                (inside if a == b else between).add(wall)
        return between, inside

    # -- playing -----------------------------------------------------------
    def toggle_wall(self, wall):
        if self.hits_dot(wall):
            return False
        self.history.append(set(self.walls))
        self.walls ^= {wall}
        return True

    def undo(self):
        if not self.history:
            return False
        self.walls = self.history.pop()
        return True

    # -- checking ----------------------------------------------------------
    def regions(self):
        """Connected areas between the walls (BFS), as bitmasks."""
        blocked = {self.cells_beside(w) for w in self.walls}
        n, todo, out = self.n, set(range(self.n ** 2)), []
        while todo:
            queue, mask = [todo.pop()], 0
            while queue:
                x = queue.pop()
                mask |= 1 << x
                r, c = divmod(x, n)
                for y, ok in ((x - n, r > 0), (x + n, r < n - 1),
                              (x - 1, c > 0), (x + 1, c < n - 1)):
                    if ok and y in todo and (min(x, y), max(x, y)) not in blocked:
                        todo.discard(y)
                        queue.append(y)
            out.append(mask)
        return out

    def galaxy_dot(self, region):
        """Index of the region's dot if it is a finished galaxy, else -1."""
        inside = [d for d, core in enumerate(self.puzzle.cores) if core & region]
        if len(inside) != 1:
            return -1
        d = inside[0]
        for x in bits(region):
            m = self.puzzle.mirrors[d][x]
            if m < 0 or not region >> m & 1:
                return -1
        for wall in self.walls:                     # no loose wall inside
            a, b = self.cells_beside(wall)
            if region >> a & 1 and region >> b & 1:
                return -1
        return d

    def finished(self):
        """{dot index: region} for every finished galaxy."""
        found = {}
        for region in self.regions():
            d = self.galaxy_dot(region)
            if d >= 0:
                found[d] = region
        return found

    def is_solved(self):
        """Checked against the rules, not against a stored picture."""
        done = self.finished()
        return len(done) == len(self.puzzle.dots) and sum(done.values()) == self.puzzle.full
