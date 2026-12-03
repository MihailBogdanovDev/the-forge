from ._util import BLACK, BLUE, WHITE, box, cyl, make


def build():
    parts = [box(21.5, 12.0, 22.5, 0, 0, 0, BLUE)]
    parts.append(box(23.0, 12.0, 2.0, 0, 0, 15.5, BLUE))  # mounting flange (tab lips)
    parts.append(cyl(5.7, 4.0, 4.75, 0, 22.5, BLUE))  # gear boss
    parts.append(cyl(2.4, 2.5, 4.75, 0, 26.5, (0.8, 0.8, 0.8)))  # output shaft
    parts.append(box(20.0, 4.0, 0.5, 4.75 - 5.0, 0, 28.5, WHITE))  # horn
    parts.append(box(2, 6, 4, -9.75, 0, 8, BLACK))  # cable gland
    return make(parts)
