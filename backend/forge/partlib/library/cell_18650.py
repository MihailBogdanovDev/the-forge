from ._util import METAL, cyl, make


def build():
    return make([
        cyl(9.0, 64.4, 0, 0, 0.0, (0.1, 0.35, 0.7)),
        cyl(3.5, 0.6, 0, 0, 64.4, METAL),
    ])
