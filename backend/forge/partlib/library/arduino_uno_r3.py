from ._util import BLACK, METAL, make, box, cyl

TEAL = (0.0, 0.4, 0.45)


def build():
    z0 = 2.0
    t = z0 + 1.6
    parts = [box(68.6, 53.3, 1.6, 0, 0, z0, TEAL)]
    parts.append(box(16, 12, 10.9, -34.3 + 6.4, 20.0, t, METAL))  # USB-B
    parts.append(box(14, 9, 11.4 + 0.0, -34.3 + 7.0, -20.5, t, BLACK))  # barrel jack
    parts.append(box(35.5, 7.0, 4.0, 5, 0, t, BLACK))  # DIP-28
    parts.append(box(50.8, 2.5, 8.5, 2, 24.5, t, BLACK))  # digital header
    parts.append(box(20.3, 2.5, 8.5, 4, -24.5, t, BLACK))  # power header
    parts.append(box(6, 6, 3.5, -12, 6, t, METAL))  # reset/crystal block
    parts.append(cyl(3.0, 6.0, 17, -14, t, (0.1, 0.1, 0.12)))  # cap
    parts.append(box(6, 6, 2.5, 25, -10, t, BLACK))  # ATmega16U2
    parts.append(box(2.0, 2.0, 0.0001 + 3.0, -33.3, -26.65 + 2, 0, METAL))  # standoff pad
    return make(parts)
