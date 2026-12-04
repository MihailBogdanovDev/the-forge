"""BH1750 ambient light sensor breakout, GY-302 style (about 18.5 x 13.9 mm; clones vary slightly)."""
from ._util import BLACK, BLUE, GOLD, METAL, WHITE, box, colored, cyl, make

T = 1.2  # PCB thickness


def build():
    pcb = box(18.5, 13.9, T, 0, 0, 0, BLUE)
    for y in (-4.2, 4.2):  # mounting holes
        pcb -= cyl(1.5, T + 1.0, 6.4, y, -0.5)
    parts = [colored(pcb, BLUE)]
    for i in range(5):  # VCC GND SCL SDA ADDR pads, no header soldered
        y = -5.08 + i * 2.54
        parts.append(cyl(0.9, 0.06, -7.8, y, T, GOLD))
        parts.append(cyl(0.45, 0.08, -7.8, y, T, BLACK))
    parts.append(box(3.0, 1.6, 0.75, 1.5, 0, T, BLACK))  # BH1750FVI
    parts.append(box(0.8, 0.8, 0.05, 1.5, 0, T + 0.75, WHITE))  # light window
    parts.append(box(2.9, 1.6, 1.1, -2.8, 3.6, T, BLACK))  # regulator
    for x, y in ((-2.8, -3.6), (0.0, -3.6), (1.5, 3.6)):  # 0603 passives
        parts.append(box(1.6, 0.8, 0.5, x, y, T, METAL))
    return make(parts)
