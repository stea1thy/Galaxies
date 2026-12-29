"""
Backtracking: the main algorithm of the project.

    search(state):
        apply the rules                      -> contradiction? prune, return
        every cell decided?                  -> solution found
        pick the undecided cell with the fewest possible dots
        for each possible dot, nearest first:
            copy the state, give the cell AND its mirror image to that dot
            search(copy)
            if that failed, drop the copy    -> this is the backtrack

The three switches exist only so benchmark.py can measure what each idea saves.
"""
from rules import State, bits, merge_sort
from solver_base import BaseSolver


class NodeLimit(Exception):
    pass


class BacktrackingSolver(BaseSolver):
    name = "Backtracking"

    def __init__(self, reach=True, forced=True, fewest_first=True,
                 max_solutions=2, node_limit=None):
        self.reach, self.forced, self.fewest_first = reach, forced, fewest_first
        self.max_solutions, self.node_limit = max_solutions, node_limit
        super().__init__()

    def _solve(self, puzzle):
        self.answer = None
        self.hit_limit = False
        try:
            self._search(State.initial(puzzle), 0)
        except NodeLimit:
            self.hit_limit = True
        s = self.stats
        self.log(f"{s['nodes']} nodes, {s['pruned']} pruned, {s['solutions']} solution(s)")
        return self.answer or [-1] * puzzle.n ** 2

    def _search(self, state, depth):
        s = self.stats
        s["nodes"] += 1
        s["max_depth"] = max(s["max_depth"], depth)
        if self.node_limit and s["nodes"] > self.node_limit:
            raise NodeLimit
        tracing = self.answer is None            # stop recording once solved

        ok, placed = state.propagate(self.reach, self.forced)
        if tracing:
            self.note_placed(placed, depth)
        if ok and not state.unresolved():
            ok = self.reach or state.connected()
            if ok:
                s["solutions"] += 1
                if self.answer is None:
                    self.answer = state.owner_map()
                return True
        if not ok:
            s["pruned"] += 1
            if tracing:
                self.note("fail", [], -1, depth)
            return False

        cell = self._choose_cell(state)
        found = False
        for d in merge_sort(state.options(cell), key=lambda k: state.p.distance(cell, k)):
            child = state.copy()
            pair = list(bits(child.assign(cell, d)))
            s["guesses"] += 1
            open_before = self.answer is None
            if open_before:
                self.note("guess", pair, d, depth + 1)
            if self._search(child, depth + 1):
                found = True
                if s["solutions"] >= self.max_solutions:
                    return True
            else:
                s["backtracks"] += 1
                if open_before:
                    self.note("undo", [], -1, depth)
        return found

    def _choose_cell(self, state):
        cells = list(bits(state.unresolved()))
        if not self.fewest_first:
            return cells[0]
        return min(cells, key=lambda x: len(state.options(x)))
