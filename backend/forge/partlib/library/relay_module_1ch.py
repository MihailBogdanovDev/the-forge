from ._util import BLACK, BLUE, WHITE, box, make


def build():
    parts = [box(50.0, 26.0, 1.6, 0, 0, 0, BLUE)]
    t = 1.6
    parts.append(box(19.0, 15.5, 17.4, -6, 2, t, (0.1, 0.3, 0.85)))  # relay cube
    parts.append(box(15.8, 10.0, 10.0, 17, -5, t, (0.1, 0.55, 0.2)))  # screw terminals
    parts.append(box(7.0, 4.0, 4.5, 17, 9, t, BLACK))  # optocoupler/transistor
    parts.append(box(8.0, 2.5, 8.0, -18, -11, t, BLACK))  # input header
    parts.append(box(3.0, 2.0, 1.5, -18, 8, t, (0.9, 0.2, 0.1)))  # LED
    return make(parts)
