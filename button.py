import pygame
from constants import C_ACCENT, C_BTN_HOVER, C_PANEL, C_TEXT_MAIN


class Button:
    def __init__(self, x, y, w, h, text, color=C_PANEL):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.color = color

    def draw(self, screen, font):
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        pygame.draw.rect(screen, C_BTN_HOVER if hover else self.color, self.rect, border_radius=8)
        pygame.draw.rect(screen, C_ACCENT, self.rect, 1, border_radius=8)
        label = font.render(self.text, True, C_TEXT_MAIN)
        screen.blit(label, label.get_rect(center=self.rect.center))

    def is_clicked(self, event):
        return (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                and self.rect.collidepoint(event.pos))
