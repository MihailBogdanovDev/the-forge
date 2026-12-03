from ._util import cyl, make, colored, cone

TERRACOTTA = (0.76, 0.38, 0.22)
SOIL = (0.25, 0.15, 0.08)


def build():
    body = cone(37.5, 54.0, 87.0, c=TERRACOTTA) - cone(34.0, 50.0, 87.0, 0, 0, 3.0)
    rim = cyl(55.0, 8.0, 0, 0, 87.0) - cyl(50.0, 8.0, 0, 0, 87.0)
    return make([
        colored(body, TERRACOTTA),
        colored(rim, TERRACOTTA),
        cyl(50.0, 4.0, 0, 0, 80.0, SOIL),
    ])
