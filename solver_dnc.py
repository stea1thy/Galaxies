"""
Divide & Conquer: split the undecided cells into clusters that share no dot,
solve each cluster on its own, split again after every bit of progress, combine.
"""
from rules import State, bits
from solver_base import BaseSolver


class DNCSolver(BaseSolver):
    name = "Divide & Conquer"

    def _solve(self, puzzle):
        state = State.initial(puzzle)
        ok, placed = state.propagate()
        self.note_placed(placed)
        self.clusters = [c.unresolved() for c in state.clusters()]
        solved = self._conquer(state) and ok
        self.stats["solutions"] = int(solved and -1 not in state.owner_map())
        return state.owner_map()

    def _conquer(self, state):
        self.stats["nodes"] += 1
        if not state.unresolved():
            return True
        parts = state.clusters()                                  # DIVIDE
        self.stats["clusters"] += len(parts)
        good = True
        for part in parts:                                        # CONQUER
            if self._probe(part):
                ok, placed = part.propagate()
                self.note_placed(placed)
            else:                       # no deduction left: guess, no undo
                self.commit_best_guess(part)
                ok, placed = part.propagate()
                self.note_placed(placed)
            good &= ok and self._conquer(part)
            for d in part.dots:                                   # COMBINE
                state.own[d], state.cand[d] = part.own[d], part.cand[d]
        return good

    def _probe(self, part):
        """Rule out a dot for a cell when assuming it breaks the cluster."""
        for cell in bits(part.unresolved()):
            for d in part.options(cell):
                trial = part.copy()
                trial.assign(cell, d)
                if not trial.propagate()[0]:
                    self.stats["pruned"] += 1
                    part.forbid(cell, d)
                    return True
        return False
