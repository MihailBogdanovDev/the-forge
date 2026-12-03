from ._util import BLACK, BLUE, GREEN, METAL, box, cyl, make, pin_row


def build():
    z0 = 8.4  # pins stub below the board
    top = z0 + 1.6
    parts = [box(55, 28, 1.6, 0, 0, z0, GREEN)]
    parts.append(box(18, 25.5, 3.0, -17.0 + 0.0, 0, top, METAL))  # WROOM shield can
    parts.append(box(6, 25.5, 0.8, -27.5 + 3.0 + 0.0, 0, top, BLACK))  # antenna keep-out
    parts.append(box(5.6, 7.5, 2.5, 25.2, 0, top, METAL))  # micro-USB
    parts.append(box(3.5, 3.5, 2.0, 18, -9, top, BLACK))  # EN
    parts.append(box(3.5, 3.5, 2.0, 18, 9, top, BLACK))  # BOOT
    parts.append(box(5, 5, 1.0, 10, 0, top, BLACK))  # CP2102
    for y in (-12.7, 12.7):
        parts.append(box(45.7 + 2.5, 2.5, 2.5, 0, y, z0 - 2.5, BLACK))
        parts.append(pin_row(19, 2.54, -22.86, y, 0, z0 - 2.5 + 0.0))
    return make(parts)
