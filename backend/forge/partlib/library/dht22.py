from ._util import BLACK, WHITE, box, make, pin_row


def build():
    parts = [box(15.0, 7.5, 18.0, 0, 0, 7.0, WHITE)]
    parts.append(box(11.0, 0.2, 12.0, 0, 3.85, 10.0, (0.7, 0.7, 0.72)))  # grille
    parts.append(box(10.0, 0.2, 1.0, 0, 3.85, 20, BLACK))
    parts.append(pin_row(4, 2.54, -3.81, 0, 0, 7.0))
    return make(parts)
