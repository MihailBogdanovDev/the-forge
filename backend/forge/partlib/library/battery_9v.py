from ._util import METAL, box, cyl, make


def build():
    return make([
        box(26.0, 17.0, 45.0, 0, 0, 0, (0.12, 0.12, 0.14)),
        box(26.0, 17.0, 1.8, 0, 0, 45.0, METAL),
        cyl(4.0, 1.2, -6.5, 0, 46.8, METAL),
        cyl(3.2, 1.2, 6.5, 0, 46.8, METAL),
        box(26.1, 17.1, 12, 0, 0, 14, (0.8, 0.55, 0.15)),
    ])
