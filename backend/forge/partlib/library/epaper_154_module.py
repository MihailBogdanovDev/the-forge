"""1.54 in 200x200 e-paper module (Waveshare outline, 48 x 33 mm; connector under the +X end)."""
from ._util import BLUE, GOLD, WHITE, box, colored, cyl, make

CONN_H = 1.6
T = 1.2  # PCB thickness
TOP = CONN_H + T


def build():
    pcb = box(48.0, 33.0, T, 0, 0, CONN_H, BLUE)
    for x in (-21.5, 21.5):
        for y in (-14.0, 14.0):
            pcb -= cyl(1.1, T + 1.0, x, y, CONN_H - 0.5)
    parts = [colored(pcb, BLUE)]
    parts.append(box(37.3, 31.8, 1.1, -0.2, 0, TOP, (0.82, 0.82, 0.8)))  # glass panel
    parts.append(box(27.6, 27.6, 0.1, -2.6, 0, TOP + 1.1, WHITE))  # 200x200 active area
    parts.append(box(2.6, 12.0, 0.15, 19.7, 0, TOP, (0.75, 0.42, 0.1)))  # flex cable
    parts.append(box(5.8, 19.9, CONN_H, 20.8, 0, 0, (0.9, 0.87, 0.75)))  # 8-pin PH2.0 socket
    parts += [box(0.5, 0.5, 0.05, 23.0, -7.0 + i * 2.0, TOP, GOLD) for i in range(8)]
    return make(parts)
