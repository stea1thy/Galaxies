"""One game on screen: input, AI turns, the backtracking visualizer, drawing."""
import colorsys
import datetime
import os
import threading

import pygame

from ai_solver import GreedySolver
from board import Board
from button import Button
from constants import *
from generator import generate
from rules import bits
from solver_backtrack import BacktrackingSolver
from solver_dnc import DNCSolver
from solver_dp import DPSolver

SOLVERS = {"Greedy": GreedySolver, "D&C": DNCSolver, "DP": DPSolver, "BT": BacktrackingSolver}
METRICS = [("correct", "Correct cells %"), ("nodes", "States visited"), ("guesses", "Guesses made"),
           ("pruned", "Dead ends pruned"), ("backtracks", "Times backtracked"),
           ("clusters", "Clusters found"), ("states", "Table entries"), ("time", "Time (us)")]
USED_BY = {"backtracks": {"BT"}, "clusters": {"D&C", "DP"}, "states": {"DP"},
           "guesses": {"Greedy", "D&C", "BT"}, "pruned": {"Greedy", "D&C", "BT"}}
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Game_logs", "all_game_logs.txt")


def dot_color(i):
    """Golden-angle hues, so neighbouring dots get clearly different colours."""
    return tuple(int(v * 255) for v in colorsys.hsv_to_rgb((i * 137.508 % 360) / 360, 0.6, 0.95))


def blend(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


class Game:
    def __init__(self, app, puzzle=None):
        self.app = app
        self.fonts = app.fonts
        self.algo = app.algorithm
        self.auto = app.auto_solve
        self.vs_cpu = app.vs_cpu and not self.auto
        self.n = app.grid_size
        self.speed = 1.0
        self.show_stats = False
        self.new_puzzle(puzzle)

    # ── setup ─────────────────────────────────────────────────────────────
    def new_puzzle(self, puzzle=None):
        self.puzzle = puzzle or generate(self.n, self.app.difficulty)
        self.n = self.puzzle.n
        self.cell = GRID_PIXELS // self.n
        self.reset()
        self.results = {}
        threading.Thread(target=self._compare, args=(self.puzzle, self.results), daemon=True).start()

    def reset(self):
        referee = BacktrackingSolver(max_solutions=1)
        self.board = Board(self.puzzle, referee.solve(self.puzzle))
        self.solver = SOLVERS[self.algo]()
        self.solver.solve(self.puzzle)
        self.turn = "Human"
        self.scores = {"Human": 0, "AI": 0}
        self.claimed = {}               # dot -> who finished it first
        self.moves = 0
        self.elapsed = 0.0
        self.started = self.auto
        self.timer = 0.0
        self.hint = self.last_ai = self.drag_dot = None
        self.records = []
        self.turn_marks = []            # state before each human turn, for undo
        self.paused = False
        self.finished_cache = {}
        self.status = "Your move" if not self.auto else "Reading the dots"
        # visualizer
        self.phase = "search" if self.auto else "play"
        self.trace_pos = 0
        self.vis_owner = [-1] * self.n ** 2
        if self.auto:                   # cells touching a dot belong to it from the start
            for d, core in enumerate(self.puzzle.cores):
                for x in bits(core):
                    self.vis_owner[x] = d
        self.vis_stack = []
        self.flash = None               # (colour, cells)
        self.live = {"guesses": 0, "dead ends": 0, "undos": 0, "depth": 0}

    @staticmethod
    def _compare(puzzle, results):
        """Run all four brains on the same dots for the stats screen."""
        truth = BacktrackingSolver(max_solutions=1).solve(puzzle)
        for name, cls in SOLVERS.items():
            s = cls()
            owner = s.solve(puzzle)
            right = sum(a == b for a, b in zip(owner, truth))
            results[name] = dict(s.stats, correct=round(100 * right / len(truth)),
                                 time=round(s.solve_us))

    # ── moves ─────────────────────────────────────────────────────────────
    def play(self, actor, wall):
        adding = wall not in self.board.walls
        if not self.board.toggle_wall(wall):
            self.solver.log("A wall cannot cut a dot")
            return False
        self.moves += 1
        self.started = True
        self.hint = None
        good = (wall in self.board.answer) == adding
        side = "AI" if actor == "AI" else "Human"
        self.scores[side] += 1 if good else -1
        self.finished_cache = self.board.finished()
        for d in self.finished_cache:
            if d not in self.claimed:
                self.claimed[d] = side
                self.scores[side] += 3
        self.records.append((datetime.datetime.now().strftime("%H:%M:%S"), actor,
                             "Place" if adding else "Erase", f"{wall[0]}({wall[1]},{wall[2]})",
                             "Correct" if good else "Wrong"))
        if self.board.is_solved():
            self.board.game_over = True
            if self.auto:
                self.board.winner = self.solver.name
            elif self.vs_cpu:
                h, a = self.scores["Human"], self.scores["AI"]
                self.board.winner = "Human" if h > a else "AI" if a > h else "Draw"
            else:
                self.board.winner = "You"
            self.status = f"Solved!  Winner: {self.board.winner}"
        return True

    def solver_wall(self, is_hint=False):
        move = self.solver.get_move(self.board, is_hint)
        return move[:3] if move else None

    # ── update ────────────────────────────────────────────────────────────
    def update(self, dt):
        if self.started and not self.board.game_over and not self.paused:
            self.elapsed += dt
        if self.show_stats or self.board.game_over:
            return
        if self.auto:
            if not self.paused:
                self.timer -= dt * self.speed
                if self.timer <= 0:
                    self.step()
        elif self.vs_cpu and self.turn == "AI":
            self.timer -= dt
            if self.timer <= 0:
                wall = self.solver_wall()
                if wall:
                    self.play("AI", wall)
                    self.last_ai = wall
                if not self.board.game_over:
                    self.status = "Your move" if wall else "AI passes. Your move"
                self.turn = "Human"

    def step(self):
        """Advance the auto solver by one event."""
        if self.board.game_over or self.phase == "done":
            return
        if self.phase == "search":
            self._search_step()
            return
        wall = self.solver_wall()
        self.timer = 0.12
        if wall:
            self.play(self.solver.name, wall)
            self.last_ai = wall
            if not self.board.game_over:
                self.status = "Drawing the walls"
        else:
            self.phase = "done"
            self.status = f"{self.solver.name} is stuck"

    def _search_step(self):
        self.flash = None
        if self.trace_pos >= len(self.solver.trace):
            self.phase = "walls"
            self.status = "Drawing the walls"
            self.timer = 0.5
            return
        kind, cells, d, depth = self.solver.trace[self.trace_pos]
        self.trace_pos += 1
        self.live["depth"] = depth
        if kind == "forced":
            for x in cells:
                self.vis_owner[x] = d
            self.flash = (C_GOOD, cells)
            self.status = "Rule: only one dot fits"
            self.timer = 0.10
        elif kind == "guess":
            self.vis_stack.append(self.vis_owner[:])
            for x in cells:
                self.vis_owner[x] = d
            self.flash = (C_GUESS, cells)
            self.live["guesses"] += 1
            self.status = f"Guess at depth {depth}"
            self.solver.log(f"Guess {divmod(cells[0], self.n)} -> dot {d + 1}")
            self.timer = 0.75
        elif kind == "fail":
            self.live["dead ends"] += 1
            self.flash = (C_BAD, [x for x, o in enumerate(self.vis_owner) if o >= 0])
            self.status = "Contradiction: prune"
            self.solver.log("Contradiction, branch pruned")
            self.timer = 0.75
        elif kind == "undo":
            self.vis_owner = self.vis_stack.pop()
            self.live["undos"] += 1
            self.status = "Backtrack: undo the guess"
            self.solver.log(f"Backtrack to depth {depth}")
            self.timer = 0.6

    # ── input ─────────────────────────────────────────────────────────────
    def layout(self):
        w, h = self.app.screen.get_size()
        grid = self.cell * self.n
        self.x0, self.y0 = MARGIN, max(MARGIN, (h - grid) // 2)
        self.sx = MARGIN + grid + 40
        self.side_h = h - 2 * MARGIN
        bx, by, bw = self.sx + 15, h - MARGIN - 45, 100
        self.buttons = {}
        rows = [[("menu", "MENU"), ("reset", "RESET"), ("new", "NEW")],
                [("hint", "HINT"), ("undo", "UNDO"), ("save", "SAVE LOG")]]
        if self.auto:
            rows[1] = [("stats", "STATS"), ("save", "SAVE LOG")]
            rows.append([("pause", "PLAY" if self.paused else "PAUSE"), ("step", "STEP")])
            rows.append([("slower", "-"), ("speed", f"{self.speed:g}x"), ("faster", "+")])
        else:
            rows.append([("stats", "STATS")])
        for i, row in enumerate(rows):
            for j, (key, text) in enumerate(row):
                self.buttons[key] = Button(bx + j * (bw + 10), by - i * 42, bw, 34, text)
        self.panel = pygame.Rect(0, 0, min(980, w - 60), min(620, h - 40))
        self.panel.center = (w // 2, h // 2)
        self.close = Button(self.panel.right - 115, self.panel.y + 15, 95, 32, "CLOSE")

    def wall_at(self, pos):
        """The internal edge closest to the mouse, if it is close enough."""
        x, y = (pos[0] - self.x0) / self.cell, (pos[1] - self.y0) / self.cell
        if not (0 <= x < self.n and 0 <= y < self.n):
            return None
        dx, dy = abs(x - round(x)), abs(y - round(y))
        if min(dx, dy) > 0.3:
            return None
        if dx < dy:
            return ('v', int(y), round(x)) if 0 < round(x) < self.n else None
        return ('h', round(y), int(x)) if 0 < round(y) < self.n else None

    def handle(self, event):
        """Returns 'menu' when the player leaves the game."""
        self.layout()
        if self.show_stats:
            if self.close.is_clicked(event) or (event.type == pygame.KEYDOWN):
                self.show_stats = False
            return None
        action = next((k for k, b in self.buttons.items() if b.is_clicked(event)), None)
        if event.type == pygame.KEYDOWN:
            action = {pygame.K_ESCAPE: "menu", pygame.K_r: "reset", pygame.K_n: "new",
                      pygame.K_h: "hint", pygame.K_u: "undo", pygame.K_s: "stats",
                      pygame.K_SPACE: "pause", pygame.K_RIGHT: "step"}.get(event.key)
        if action in self.buttons:
            return self.press(action)
        if self.auto or self.board.game_over or self.turn != "Human":
            return None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            wall = self.wall_at(event.pos)
            mark = (len(self.board.history), dict(self.scores), dict(self.claimed))
            if not wall or not self.play("Human", wall):
                return None
            self.turn_marks.append(mark)
            if self.vs_cpu and not self.board.game_over:
                self.turn, self.timer, self.status = "AI", 0.7, "AI is thinking"
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.drag_dot = self.dot_at(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 3:
            self.add_note(event.pos)
        return None

    def press(self, action):
        if action == "menu":
            self.save_log()
            return "menu"
        if action == "reset":
            self.save_log()
            self.reset()
        elif action == "new":
            self.save_log()
            self.new_puzzle()
        elif action == "save":
            self.save_log()
            self.solver.log("Log saved")
        elif action == "stats":
            self.show_stats = True
        elif action == "pause":
            self.paused = not self.paused
        elif action == "step":
            self.paused = True
            self.step()
        elif action in ("slower", "faster"):
            i = SPEEDS.index(self.speed) + (1 if action == "faster" else -1)
            self.speed = SPEEDS[max(0, min(i, len(SPEEDS) - 1))]
        elif self.board.game_over or self.turn != "Human":
            return None
        elif action == "hint":
            self.hint = self.solver_wall(is_hint=True)
            self.solver.log("Hint shown on the board" if self.hint else "No hint: solver is stuck")
        elif action == "undo":
            if self.turn_marks:         # takes back the AI reply and the points too
                size, self.scores, self.claimed = self.turn_marks.pop()
                while len(self.board.history) > size:
                    self.board.undo()
                self.finished_cache = self.board.finished()
                self.hint = self.last_ai = None
                self.solver.log("Undo")
        return None

    def dot_at(self, pos):
        for i, (a, b) in enumerate(self.puzzle.dots):
            dx = pos[0] - self.x0 - b * self.cell / 2
            dy = pos[1] - self.y0 - a * self.cell / 2
            if dx * dx + dy * dy < (0.35 * self.cell) ** 2:
                return i
        return None

    def add_note(self, pos):
        """Right-drag from a dot to a cell: note the cell and its mirror image."""
        d, self.drag_dot = self.drag_dot, None
        c, r = (pos[0] - self.x0) // self.cell, (pos[1] - self.y0) // self.cell
        if d is None or not (0 <= r < self.n and 0 <= c < self.n):
            return
        x = r * self.n + c
        m = self.puzzle.mirrors[d][x]
        if m < 0:
            self.solver.log("Mirror image is off the grid")
            return
        value = -1 if self.board.grid[r][c].note == d else d
        for y in (x, m):
            self.board.grid[y // self.n][y % self.n].note = value

    def save_log(self):
        if not self.records:
            return
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"\n{'=' * 60}\n{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  "
                    f"{self.n}x{self.n} {self.app.difficulty}  AI: {self.solver.name}\n{'=' * 60}\n")
            for t, actor, act, where, result in self.records:
                f.write(f"{t} | {actor:<20} | {act:<5} | {where:<8} | {result}\n")
        self.records = []

    # ── drawing ───────────────────────────────────────────────────────────
    def rect_of(self, x):
        r, c = divmod(x, self.n)
        return pygame.Rect(self.x0 + c * self.cell, self.y0 + r * self.cell, self.cell, self.cell)

    def draw_wall(self, screen, wall, color, width=6):
        kind, r, c = wall
        x, y = self.x0 + c * self.cell, self.y0 + r * self.cell
        end = (x + self.cell, y) if kind == 'h' else (x, y + self.cell)
        pygame.draw.line(screen, color, (x, y), end, width)
        for p in ((x, y), end):
            pygame.draw.circle(screen, color, p, width // 2)

    def draw(self):
        screen = self.app.screen
        self.layout()
        screen.fill(C_BG)
        self.draw_board(screen)
        self.draw_sidebar(screen)
        if self.show_stats:
            self.draw_stats(screen)

    def draw_board(self, screen):
        size = self.cell * self.n
        pygame.draw.rect(screen, C_CELL, (self.x0, self.y0, size, size))
        for x, d in enumerate(self.vis_owner):                      # visualizer colours
            if d >= 0:
                pygame.draw.rect(screen, blend(C_CELL, dot_color(d), 0.45), self.rect_of(x))
        for d, region in self.finished_cache.items():               # finished galaxies
            for x in bits(region):
                pygame.draw.rect(screen, blend(C_CELL, dot_color(d), 0.62), self.rect_of(x))
        if self.flash:
            color, cells = self.flash
            for x in cells:
                pygame.draw.rect(screen, blend(C_CELL, color, 0.6), self.rect_of(x))
        for i in range(self.n + 1):
            k = i * self.cell
            pygame.draw.line(screen, C_GRID, (self.x0 + k, self.y0), (self.x0 + k, self.y0 + size))
            pygame.draw.line(screen, C_GRID, (self.x0, self.y0 + k), (self.x0 + size, self.y0 + k))
        if self.auto and self.phase == "search":                    # D&C / DP clusters
            for i, mask in enumerate(self.solver.clusters):
                for x in bits(mask):
                    pygame.draw.rect(screen, dot_color(i + 3), self.rect_of(x).inflate(-8, -8), 2)
        for row in self.board.grid:                                 # player's notes
            for cell in row:
                if cell.note >= 0:
                    a, b = self.puzzle.dots[cell.note]
                    here = pygame.Vector2(self.rect_of(cell.r * self.n + cell.c).center)
                    way = pygame.Vector2(self.x0 + b * self.cell / 2, self.y0 + a * self.cell / 2) - here
                    if way.length() > 1:
                        way.scale_to_length(self.cell * 0.28)
                    color = dot_color(cell.note)
                    pygame.draw.line(screen, color, here - way, here + way, 3)
                    pygame.draw.circle(screen, color, here + way, 5)
        for wall in self.board.walls:
            self.draw_wall(screen, wall, C_AI if wall == self.last_ai else C_WALL)
        pygame.draw.rect(screen, C_WALL, (self.x0 - 3, self.y0 - 3, size + 6, size + 6), 6, border_radius=3)
        if self.hint:
            self.draw_wall(screen, self.hint, C_GUESS, 8)
        if not self.auto and self.turn == "Human" and not self.board.game_over and not self.show_stats:
            wall = self.wall_at(pygame.mouse.get_pos())
            if wall and not self.board.hits_dot(wall):
                self.draw_wall(screen, wall, C_BAD if wall in self.board.walls else C_ACCENT, 4)
        radius = max(7, self.cell // 7)
        for i, (a, b) in enumerate(self.puzzle.dots):
            p = (self.x0 + b * self.cell // 2, self.y0 + a * self.cell // 2)
            pygame.draw.circle(screen, (10, 10, 18), p, radius + 2)
            pygame.draw.circle(screen, C_WALL, p, radius)
            pygame.draw.circle(screen, dot_color(i), p, radius - 3)

    def text(self, screen, s, pos, font="sm", color=C_TEXT_MAIN):
        surf = self.fonts[font].render(s, True, color)
        screen.blit(surf, pos)
        return surf.get_width()

    def draw_sidebar(self, screen):
        box = pygame.Rect(self.sx, MARGIN, SIDEBAR_WIDTH, self.side_h)
        pygame.draw.rect(screen, C_PANEL, box, border_radius=10)
        pygame.draw.rect(screen, C_ACCENT, box, 1, border_radius=10)
        x, y = self.sx + 20, MARGIN + 15
        self.text(screen, "TIME", (x, y), "sm", C_TEXT_DIM)
        self.text(screen, f"{int(self.elapsed) // 60:02}:{int(self.elapsed) % 60:02}", (x, y + 20), "lg", C_ACCENT)
        self.text(screen, "MOVES", (x + 125, y), "sm", C_TEXT_DIM)
        self.text(screen, str(self.moves), (x + 125, y + 20), "lg")
        self.text(screen, "GALAXIES", (x + 215, y), "sm", C_TEXT_DIM)
        self.text(screen, f"{len(self.finished_cache)}/{len(self.puzzle.dots)}", (x + 215, y + 20), "lg")
        color = C_GOOD if self.board.game_over else C_BAD if "stuck" in self.status else C_ACCENT
        self.text(screen, self.status, (x, y + 72), "md", color)
        self.text(screen, f"AI: {self.solver.name}", (x, y + 100), "sm", C_TEXT_DIM)
        if self.auto:
            for i, (k, v) in enumerate(self.live.items()):
                self.text(screen, k.upper(), (x + i * 82, y + 130), "xs", C_TEXT_DIM)
                self.text(screen, str(v), (x + i * 82, y + 145), "md")
        else:
            self.text(screen, f"You: {self.scores['Human']}", (x, y + 135), "md")
            if self.vs_cpu:
                self.text(screen, f"AI: {self.scores['AI']}", (x + 125, y + 135), "md", C_AI)
        top = y + 185
        pygame.draw.line(screen, C_GRID, (self.sx + 10, top), (self.sx + SIDEBAR_WIDTH - 10, top))
        room = min(b.rect.y for b in self.buttons.values()) - top - 15
        for i, line in enumerate(self.solver.logs[::-1][:max(0, room // 20)]):
            self.text(screen, f"> {line}"[:46], (x, top + 10 + i * 20), "log", C_TEXT_DIM if i else C_TEXT_MAIN)
        for b in self.buttons.values():
            b.draw(screen, self.fonts["sm"])

    def draw_stats(self, screen):
        dim = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 170))
        screen.blit(dim, (0, 0))
        p = self.panel
        pygame.draw.rect(screen, C_BG, p, border_radius=12)
        pygame.draw.rect(screen, C_ACCENT, p, 1, border_radius=12)
        self.text(screen, "Four brains on this puzzle", (p.x + 25, p.y + 15), "lg")
        self.close.draw(screen, self.fonts["sm"])
        col = (p.w - 50 - 210) // 4
        row = 29
        top = p.y + 75
        for i, name in enumerate(ALGORITHMS):
            x = p.x + 235 + i * col
            if name == self.algo:
                pygame.draw.rect(screen, C_PANEL, (x - 10, top - 5, col - 8, row * 9 + 8), border_radius=6)
            self.text(screen, name, (x, top), "md", C_ACCENT if name == self.algo else C_TEXT_MAIN)
        for j, (key, label) in enumerate(METRICS):
            y = top + (j + 1) * row + 3
            self.text(screen, label, (p.x + 25, y), "sm", C_TEXT_DIM)
            for i, name in enumerate(ALGORITHMS):
                value = "..." if name not in self.results else \
                    "-" if name not in USED_BY.get(key, ALGORITHMS) else str(self.results[name][key])
                self.text(screen, value, (p.x + 235 + i * col, y), "sm")
        y = top + 9 * row + 25
        w = (p.w - 50 - 30) // 3
        for k, (key, title) in enumerate((("correct", "Correct cells %"), ("nodes", "States visited"),
                                          ("time", "Time (us)"))):
            self.draw_bars(screen, pygame.Rect(p.x + 25 + k * (w + 15), y, w, p.bottom - y - 20), key, title)

    def draw_bars(self, screen, box, key, title):
        pygame.draw.rect(screen, C_PANEL, box, border_radius=8)
        self.text(screen, title, (box.x + 12, box.y + 8), "sm")
        values = [self.results.get(a, {}).get(key, 0) for a in ALGORITHMS]
        top, base = max(values + [1]), box.bottom - 26
        w = (box.w - 30) // 4
        for i, (name, v) in enumerate(zip(ALGORITHMS, values)):
            h = max(2, int((base - box.y - 52) * v / top))
            x = box.x + 15 + i * w
            pygame.draw.rect(screen, C_ACCENT if name == self.algo else C_ACTIVE,
                             (x + 5, base - h, w - 10, h), border_radius=3)
            for s, yy in ((str(v), base - h - 18), (name, base + 5)):
                t = self.fonts["xs"].render(s, True, C_TEXT_MAIN)
                screen.blit(t, (x + w // 2 - t.get_width() // 2, yy))
