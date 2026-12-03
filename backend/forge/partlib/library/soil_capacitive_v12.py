from ._util import BLACK, WHITE, box, make

DARK = (0.08, 0.12, 0.1)


def build():
    parts = [box(23.0, 98.0, 1.6, 0, 0, 0, DARK)]
    t = 1.6
    parts.append(box(9.6, 6.0, 2.4, 0, 44, t, WHITE))  # 3-pin JST
    parts.append(box(5.0, 4.0, 1.0, 0, 33, t, BLACK))  # 555 timer
    parts.append(box(4.0, 3.0, 1.2, 6, 25, t, BLACK))  # regulator
    parts.append(box(23.0, 0.1, 0.1, 0, 27, t, (0.8, 0.7, 0.3)))  # sensing-area line
    return make(parts)
