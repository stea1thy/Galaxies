"""Window, menu and settings screens. The game itself is in game.py."""
import math
import random
import sys

import pygame

from button import Button
from constants import *
from game import Game

UI_FONTS = "segoeui,helveticaneue,arial,dejavusans"
SIZE = (MARGIN * 2 + GRID_PIXELS + 40 + SIDEBAR_WIDTH, 700)


class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode(SIZE)
        pygame.display.set_caption("Galaxies Backtracking AI")
        self.clock = pygame.time.Clock()
        font = pygame.font.SysFont
        self.fonts = {"xs": font(UI_FONTS, 12), "sm": font(UI_FONTS, 15), "md": font(UI_FONTS, 19, bold=True),
                      "lg": font(UI_FONTS, 32, bold=True), "xl": font(UI_FONTS, 76, bold=True),
                      "log": font("consolas,menlo,dejavusansmono", 13)}
        self.grid_size, self.difficulty, self.algorithm = 7, "Hard", "BT"
        self.vs_cpu = self.auto_solve = False
        self.mode, self.game = "Menu", None
        self.background = self.make_background()

    @staticmethod
    def make_background():
        """A spiral galaxy drawn from code, so there is no image file to load."""
        w, h = SIZE
        surf, rng = pygame.Surface(SIZE), random.Random(7)
        surf.fill(C_BG)
        for _ in range(500):
            v = rng.randint(50, 170)
            surf.set_at((rng.randrange(w), rng.randrange(h)), (v, v, min(255, v + 40)))
        for i in range(5200):
            t = rng.random() ** 0.7
            angle = t * 7 + (i % 2) * math.pi + rng.gauss(0, 0.22 + 0.2 * (1 - t))
            r = t * 520
            x, y = w / 2 + r * math.cos(angle), h / 2 + r * 0.55 * math.sin(angle)
            base = (255, 205, 120) if t < 0.3 else (150, 110, 235)
            k = rng.uniform(0.15, 0.55) * (1 - 0.5 * t)
            pygame.draw.circle(surf, tuple(int(a + (b - a) * k) for a, b in zip(C_BG, base)), (x, y), rng.choice((1, 1, 2)))
        return surf

    # ── screens ───────────────────────────────────────────────────────────
    def center_text(self, s, y, font, color=C_TEXT_MAIN):
        t = self.fonts[font].render(s, True, color)
        self.screen.blit(t, t.get_rect(center=(SIZE[0] // 2, y)))

    def menu_buttons(self):
        cx = SIZE[0] // 2
        return {"solo": Button(cx - 130, 370, 260, 50, "SOLO PLAY"),
                "vs": Button(cx - 130, 435, 260, 50, "MIND VS MACHINE"),
                "auto": Button(cx - 130, 500, 260, 50, "WATCH THE AI SOLVE")}

    def settings_buttons(self):
        cx, out = SIZE[0] // 2, {}
        rows = [("grid_size", SIZES, 200, 90), ("difficulty", DIFFICULTIES, 290, 123), ("algorithm", ALGORITHMS, 380, 90)]
        for attr, options, y, w in rows:
            for i, v in enumerate(options):
                text = f"{v}x{v}" if attr == "grid_size" else v
                out[attr, v] = Button(cx - 130 + i * (w + 10), y, w, 42, text,
                                      C_ACTIVE if getattr(self, attr) == v else C_PANEL)
        out["start", None] = Button(cx - 110, 500, 220, 55, "START", (150, 100, 20))
        out["back", None] = Button(cx - 110, 570, 220, 40, "BACK")
        return out

    def draw(self):
        if self.mode == "Game":
            self.game.draw()
            return
        self.screen.blit(self.background, (0, 0))
        if self.mode == "Menu":
            self.center_text("GALAXIES AI", 200, "xl", C_ACCENT)
            self.center_text("One dot per galaxy. Every galaxy looks the same upside down.", 275, "md")
            buttons = self.menu_buttons()
        else:
            shade = pygame.Surface(SIZE, pygame.SRCALPHA)
            shade.fill((*C_BG, 190))
            self.screen.blit(shade, (0, 0))
            self.center_text("GAME SETUP", 120, "lg", C_ACCENT)
            for label, y in (("GRID SIZE", 212), ("DIFFICULTY", 302), ("AI BRAIN", 392)):
                self.screen.blit(self.fonts["md"].render(label, True, C_TEXT_MAIN), (SIZE[0] // 2 - 290, y - 2))
            buttons = self.settings_buttons()
        for b in buttons.values():
            b.draw(self.screen, self.fonts["md"])

    def handle(self, event):
        if self.mode == "Game":
            if self.game.handle(event) == "menu":
                self.mode, self.game = "Menu", None
        elif self.mode == "Menu":
            for key, b in self.menu_buttons().items():
                if b.is_clicked(event):
                    self.vs_cpu, self.auto_solve, self.mode = key == "vs", key == "auto", "Settings"
                    return
        else:
            for (attr, value), b in self.settings_buttons().items():
                if b.is_clicked(event):
                    if attr == "start":
                        self.center_text("Building a puzzle with one solution...", 635, "sm", C_ACCENT)
                        pygame.display.flip()
                        self.game, self.mode = Game(self), "Game"
                    elif attr == "back":
                        self.mode = "Menu"
                    else:
                        setattr(self, attr, value)
                    return

    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    if self.game:
                        self.game.save_log()
                    pygame.quit()
                    sys.exit()
                self.handle(event)
            if self.mode == "Game":
                self.game.update(dt)
            self.draw()
            pygame.display.flip()
