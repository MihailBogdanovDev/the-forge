from ._util import BLACK, METAL, box, make, pin_row


def build():
    parts = [box(27.0, 27.0, 1.2, 0, 0, 0, (0.05, 0.1, 0.4))]
    parts.append(box(26.0, 19.0, 2.8, 0, -3.0, 1.2, (0.02, 0.02, 0.05)))  # glass + panel
    parts.append(box(10.2, 2.5, 1.5, 0, 11.5, 1.2, BLACK))  # header
    parts.append(pin_row(4, 2.54, -3.81, 11.5, 1.2, 2.8))
    return make(parts)
