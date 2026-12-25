gray = "#A0A0A0"
red = "#C84A20"
color_dark = "#202020"

W = 2.7
D = 1.1
H = 3.6
post_size = 0.09

# 1. Стойки и перфорация (на внешней грани X)
for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        box("post", (x, y, H/2), (post_size, post_size, H), gray, 0.8)
        x_dir = 1 if x > 0 else -1
        for z in range(1, 36):
            z_pos = z * 0.1
            box("perf_x", (x + x_dir * (post_size/2), y, z_pos), (0.005, 0.02, 0.02), color_dark, 0.5)

# 2. Опорные пластины
for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        box("plate", (x, y, 0.01), (0.16, 0.16, 0.02), gray, 0.8)
        box("hole", (x + 0.05, y, 0.015), (0.02, 0.02, 0.025), color_dark, 0.5)
        box("hole", (x - 0.05, y, 0.015), (0.02, 0.02, 0.025), color_dark, 0.5)

# 3. Горизонтальные балки (красные)
for z in [1.8, 3.4]:
    for y in [-D/2, D/2]:
        box("beam", (0, y, z), (W - post_size, 0.08, 0.12), red, 0.4)

# 4. Диагональные распорки в боковых рамах (крестовины X)
for x in [-W/2, W/2]:
    # Верхний ярус (X)
    beam("diag_top_1", (x, -D/2, 1.8), (x, D/2, 3.4), (0.04, 0.04), gray, 0.8)
    beam("diag_top_2", (x, D/2, 1.8), (x, -D/2, 3.4), (0.04, 0.04), gray, 0.8)
    # Нижний ярус (X)
    beam("diag_bot_1", (x, -D/2, 0.2), (x, D/2, 1.8), (0.04, 0.04), gray, 0.8)
    beam("diag_bot_2", (x, D/2, 0.2), (x, -D/2, 1.8), (0.04, 0.04), gray, 0.8)

# 5. Крепежные кронштейны (замки) на балках
for x in [-W/2, W/2]:
    for z in [1.8, 3.4]:
        for y in [-D/2, D/2]:
            box("bracket", (x, y, z), (0.12, 0.12, 0.18), red, 0.4)