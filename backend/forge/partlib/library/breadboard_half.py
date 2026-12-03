from ._util import BLACK, WHITE, box, make

RED = (0.8, 0.1, 0.1)
BLU = (0.1, 0.2, 0.8)


def board(w, d=55.0):
    parts = [box(w, d, 8.5, 0, 0, 0, WHITE)]
    parts.append(box(w - 2, 7.0, 0.5, 0, 0, 8.5, (0.8, 0.8, 0.78)))  # centre channel
    for y, c in ((22.6, RED), (20.6, BLU), (-20.6, RED), (-22.6, BLU)):
        parts.append(box(w - 6, 0.7, 0.5, 0, y, 8.5, c))  # rail stripes
    for xi in range(-int((w - 14) / 2 / 2.54), int((w - 14) / 2 / 2.54) + 1, 5):
        for y in (-13.0, 13.0):
            parts.append(box(2.4, 8.0, 0.5, xi * 2.54, y, 8.5, (0.82, 0.82, 0.8)))  # hole groups
    return make(parts)


def build():
    return board(83.0)
