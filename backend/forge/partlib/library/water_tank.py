from build123d import Align, Box, fillet

from ._util import box, colored, cyl, make

BLUE_TR = (0.55, 0.8, 0.95)


def build():
    b = Box(120, 90, 130, align=(Align.CENTER, Align.CENTER, Align.MIN))
    b = fillet(b.edges(), 6)
    return make([
        colored(b, BLUE_TR),
        cyl(20.0, 10.0, 30.0, 0, 130.0, (0.9, 0.9, 0.95)),
        box(70.0, 4.0, 0.1, -10.0, 0, 130.0, (0.35, 0.65, 0.9)),
    ])
