"""Greedy: apply the rules, then commit to the nearest dot and never go back."""
from rules import State
from solver_base import BaseSolver


class GreedySolver(BaseSolver):
    name = "Greedy"

    def _solve(self, puzzle):
        state = State.initial(puzzle)
        while True:
            self.stats["nodes"] += 1
            ok, placed = state.propagate()
            self.note_placed(placed)
            if not ok:
                self.stats["pruned"] += 1
                self.log("Contradiction, but greedy cannot undo")
                break
            if not state.unresolved():
                self.stats["solutions"] = 1
                break
            self.commit_best_guess(state)
        return state.owner_map()
