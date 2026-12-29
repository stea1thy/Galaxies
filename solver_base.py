"""Common interface for the four AI brains."""
import time
from rules import State, merge_sort


class BaseSolver:
    name = "Base"

    def __init__(self):
        self.logs = [f"AI Ready ({self.name})"]
        self.reset()

    def reset(self):
        self.puzzle = None
        self.owner = None        # owner[cell] = dot index, or -1 if undecided
        self.trace = []          # events replayed by the visualizer
        self.clusters = []
        self.solve_us = 0
        self.stats = {"nodes": 0, "guesses": 0, "pruned": 0, "backtracks": 0,
                      "max_depth": 0, "solutions": 0, "clusters": 0, "states": 0}

    def log(self, message):
        self.logs = (self.logs + [message])[-8:]

    # -- solving -----------------------------------------------------------
    def solve(self, puzzle):
        """Work out cell ownership from the dots only."""
        self.reset()
        start = time.perf_counter()
        self.owner = self._solve(puzzle)
        self.solve_us = (time.perf_counter() - start) * 1e6
        self.puzzle = puzzle
        return self.owner

    def _solve(self, puzzle):
        raise NotImplementedError

    def note(self, kind, cells, dot, depth=0):
        """kind: forced | guess | fail | undo"""
        self.trace.append((kind, tuple(cells), dot, depth))

    def note_placed(self, placed, depth=0):
        for cell, d in placed:
            self.note("forced", [cell], d, depth)

    def commit_best_guess(self, state):
        """Greedy choice: nearest dot for the cell with fewest options. No undo."""
        best = None
        for cell in range(state.p.n ** 2):
            if state.unresolved() >> cell & 1:
                opts = state.options(cell)
                d = min(opts, key=lambda k: state.p.distance(cell, k))
                key = (len(opts), state.p.distance(cell, d))
                if best is None or key < best[0]:
                    best = (key, cell, d)
        _, cell, d = best
        self.stats["guesses"] += 1
        self.note("guess", [cell, state.p.mirrors[d][cell]], d)
        state.assign(cell, d)

    # -- playing -----------------------------------------------------------
    def get_move(self, board, is_hint=False):
        """
        Next wall as (kind, r, c, action), or None when this solver is stuck.
        A wrong wall is erased first, then missing walls are added.
        """
        if self.puzzle is not board.puzzle:
            self.solve(board.puzzle)
        target, inside = board.walls_from_owner(self.owner)
        wrong = merge_sort(list(board.walls & inside))
        if wrong:
            if not is_hint:
                self.log(f"Erase wall {wrong[0]}")
            return (*wrong[0], "erase")
        missing = target - board.walls
        if not missing:
            if not is_hint:
                self.log("No further move found")
            return None
        # Finish the galaxy that needs the fewest walls first.
        need = {}
        for wall in missing:
            for x in board.cells_beside(wall):
                need[self.owner[x]] = need.get(self.owner[x], 0) + 1
        order = merge_sort(list(missing), key=lambda w: (
            min(need[self.owner[x]] for x in board.cells_beside(w)), w))
        if not is_hint:
            self.log(f"Wall {order[0][0]} ({order[0][1]},{order[0][2]})")
        return (*order[0], "place")
