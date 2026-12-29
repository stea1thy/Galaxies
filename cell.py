class Cell:
    """One grid square: its position and the dot the player noted for it."""

    def __init__(self, r, c):
        self.r = r
        self.c = c
        self.note = -1

    def __repr__(self):
        return f"Cell({self.r}, {self.c})"
