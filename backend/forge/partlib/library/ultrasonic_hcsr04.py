from ._util import BLACK, BLUE, METAL, box, cyl, make, pin_row


def build():
    parts = [box(45.0, 20.0, 1.6, 0, 0, 0, BLUE)]
    t = 1.6
    for x in (-12.5, 12.5):
        parts.append(cyl(8.0, 13.0, x, 0, t, METAL))
        parts.append(cyl(6.2, 0.4, x, 0, t + 13.0, BLACK))
    parts.append(box(3.0, 8.0, 2.0, 0, 0, t, METAL))  # crystal
    parts.append(box(10.2, 2.5, 2.5, 0, -8.5, t, BLACK))
    parts.append(pin_row(4, 2.54, -3.81, -8.5, t, 8.0))
    return make(parts)
