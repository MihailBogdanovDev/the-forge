from ._util import BLACK, METAL, WHITE, box, cyl, make


def build():
    parts = [cyl(12.0, 25.0, 0, -4.5, 0, METAL)]  # motor can
    parts.append(cyl(12.0, 15.0, 0, -4.5, 25.0, BLACK))  # impeller housing
    parts.append(cyl(6.0, 5.0, 0, -4.5, 40.0, BLACK))  # inlet
    parts.append(cyl(4.0, 9.0, 0, 7.5, 33.0, WHITE, axis="y"))  # outlet nozzle (to y=16.5)
    parts.append(box(2.0, 2.0, 4.0, 6, -4.5 - 8, 2, (0.8, 0.1, 0.1)))  # leads
    parts.append(box(2.0, 2.0, 4.0, -6, -4.5 - 8, 2, BLACK))
    return make([p for p in parts])
