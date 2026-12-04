"""Seeed Studio XIAO ESP32C3, from the published 21 x 17.8 mm outline (no freely licensed STEP exists)."""
from ._util import BLACK, GOLD, METAL, box, cyl, make

PCB = (0.07, 0.07, 0.09)
T = 1.2  # PCB thickness


def build():
    parts = [box(21.0, 17.8, T, 0, 0, 0, PCB)]
    for y in (-7.7, 7.7):  # castellated pads, 7 per long edge at 2.54 mm pitch
        parts += [box(1.7, 2.4, 0.05, -7.62 + i * 2.54, y, T, GOLD) for i in range(7)]
    parts.append(box(7.35, 8.94, 3.2, -8.33, 0, T, METAL))  # USB-C, overhangs the -X edge
    parts.append(box(0.1, 7.0, 1.6, -12.0, 0, T + 0.8, BLACK))  # USB-C mouth
    parts.append(box(11.5, 10.5, 2.2, 2.0, 0, T, METAL))  # RF shield can
    for y in (-5.5, 5.5):  # RESET / BOOT
        parts.append(box(2.4, 1.8, 1.0, -8.0, y, T, METAL))
        parts.append(cyl(0.5, 0.5, -8.0, y, T + 1.0, BLACK))
    parts.append(cyl(1.1, 1.0, 9.2, -3.8, T, GOLD))  # u.FL antenna socket
    parts.append(box(1.6, 3.2, 0.8, 9.3, 2.5, T, BLACK))  # LED / passives
    return make(parts)
