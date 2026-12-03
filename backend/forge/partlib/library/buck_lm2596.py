from ._util import BLACK, BLUE, METAL, box, cyl, make


def build():
    parts = [box(43.0, 21.0, 1.6, 0, 0, 0, BLUE)]
    t = 1.6
    parts.append(cyl(4.0, 12.4, -10, -6, t, BLACK))  # electrolytics
    parts.append(cyl(4.0, 11.0, 4, -6, t, BLACK))
    parts.append(box(12.0, 12.0, 8.0, 14, 3, t, (0.15, 0.15, 0.18)))  # inductor
    parts.append(box(10.0, 8.0, 4.5, -2, 6, t, BLACK))  # LM2596 TO-263
    parts.append(box(9.5, 4.8, 10.0, -16, 7, t, (0.15, 0.3, 0.85)))  # trimpot
    parts.append(box(5.0, 8.0, 4.0, -19, -3, t, (0.1, 0.55, 0.2)))  # terminal
    return make(parts)
