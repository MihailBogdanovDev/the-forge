from ._util import BLACK, METAL, WHITE, box, make, pin_row


def build():
    parts = [box(79.0, 38.0, 1.4, -5.0, 0, 0, (0.88, 0.88, 0.84))]  # e-paper glass
    parts.append(box(76.0, 32.0, 0.2, -5.0, 0, 1.4, WHITE))
    parts.append(box(10.0, 38.0, 1.6, 39.5 - 0.0, 0, 0, (0.05, 0.35, 0.15)))  # FPC breakout PCB
    parts.append(box(2.5, 20.3, 2.5, 41.0, 0, 1.6, BLACK))  # 8-pin header
    for i in range(8):
        parts.append(box(0.64, 0.64, 2.9, 41.0, -8.89 + i * 2.54, 4.1, METAL))
    return make(parts)
