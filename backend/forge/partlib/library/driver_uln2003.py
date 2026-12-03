from ._util import BLACK, BLUE, WHITE, box, make, pin_row


def build():
    parts = [box(35.0, 32.0, 1.6, 0, 0, 0, BLUE)]
    t = 1.6
    parts.append(box(19.5, 6.5, 4.5, -2, 4, t, BLACK))  # ULN2003 DIP-16
    parts.append(box(12.0, 6.0, 8.0, -9, -12, t, WHITE))  # 5-pin motor socket
    parts.append(box(13.0, 2.5, 2.5, 10, -14.5, t, BLACK))  # input header base
    parts.append(pin_row(4, 2.54, 5.4, -14.5, t + 2.5, 15.0 - t - 2.5))  # long pins up to 15
    for i in range(4):  # LEDs
        parts.append(box(3.0, 2.0, 1.5, -12 + i * 6, 12.5, t, (0.9, 0.2, 0.1)))
    parts.append(box(8.0, 4.0, 5.0, 12, 11, t, BLACK))  # power switch
    return make(parts)
