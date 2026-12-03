from ._util import BLACK, BLUE, METAL, box, make


def build():
    parts = [box(26.0, 17.0, 1.2, 0, 0, 0, BLUE)]
    t = 1.2
    parts.append(box(8.0, 6.0, 2.8, -9.0, 0, t, METAL))  # micro-USB
    parts.append(box(5.0, 4.0, 1.5, 3, 4, t, BLACK))  # TP4056
    parts.append(box(5.0, 4.0, 1.5, 9, -4, t, BLACK))  # DW01
    parts.append(box(3.0, 2.0, 1.5, 3, -5, t, (0.9, 0.1, 0.1)))  # LED red
    parts.append(box(3.0, 2.0, 1.5, 7, -5, t - 0.0, (0.1, 0.8, 0.2)))  # LED green
    return make(parts)
