from ._util import METAL, WHITE, box, cyl, make


def build():
    parts = [cyl(14.0, 16.5, 0, 0, 0, METAL)]
    parts.append(cyl(4.5, 2.5, 0, 0, 16.5, METAL))  # boss
    parts.append(cyl(2.5, 2.5, 0, 0, 16.5, (0.85, 0.85, 0.3)))  # shaft
    parts.append(box(7.0, 35.0, 0.8, 0, 0, 14.5, METAL))  # mounting ears
    parts.append(box(14.6, 3.5, 11.0, 0, 15.5 + 0.0, 3.0, (0.1, 0.3, 0.8)))  # blue wire connector body
    parts.append(box(11.0, 2.0, 7.0, 0, 17.0 - 0.0, 5.0, WHITE))  # plug
    return make(parts)
