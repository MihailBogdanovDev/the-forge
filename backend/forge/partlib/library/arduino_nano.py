from ._util import BLACK, BLUE, METAL, box, make, pin_row


def build():
    z0 = 3.6
    t = z0 + 1.6
    parts = [box(43, 18, 1.6, 0, 0, z0, (0.0, 0.3, 0.5))]
    parts.append(box(7.6, 8.0, 2.8, -21.5 + 3.6, 0, t, METAL))  # mini-USB
    parts.append(box(7.0, 7.0, 1.0, 4, 0, t, BLACK))  # ATmega328
    parts.append(box(5.0, 5.0, 1.0, -8, 0, t, BLACK))  # CH340
    parts.append(box(3.5, 3.5, 1.5, 15, 0, t, METAL))
    for y in (-7.62, 7.62):
        parts.append(box(38.1 + 2.5, 2.5, 2.0, 0.5, y, z0 - 2.0, BLACK))
        parts.append(pin_row(15, 2.54, -17.78 + 0.5, y, 0, z0 - 2.0))
    return make(parts)
