gray = "#909090"
red = "#B74425"
for x in [-1.0, 1.0]:
    for y in [-0.45, 0.45]:
        box("post", (x, y, 1.5), (0.08, 0.08, 3.0), gray, 0.7)
        box("foot", (x, y, 0.01), (0.14, 0.14, 0.02), gray, 0.7)
for z in [1.45, 2.70]:
    for y in [-0.45, 0.45]:
        box("beam", (0, y, z), (2.0, 0.06, 0.12), red, 0.3)
for x in [-1.0, 1.0]:
    for i in range(5):
        z1 = 0.18 + i * 0.65
        z2 = 0.83 + i * 0.65
        y1 = -0.45 if i % 2 == 0 else 0.45
        y2 = 0.45 if i % 2 == 0 else -0.45
        beam("diag", (x, y1, z1), (x, y2, z2), (0.04, 0.04), gray, 0.7)
    box("tie_bot", (x, 0, 0.18), (0.04, 0.9, 0.04), gray, 0.7)
    box("tie_top", (x, 0, 2.78), (0.04, 0.9, 0.04), gray, 0.7)
for x in [-1.0, 1.0]:
    for y in [-0.45, 0.45]:
        for z in [1.45, 2.70]:
            box("conn", (x, y, z), (0.06, 0.10, 0.16), red, 0.3)