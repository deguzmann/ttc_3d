gray = "#A0A0A0"
red = "#C84A20"
dark = "#202020"

W = 2.7
D = 1.1
H = 3.6
post_size = 0.09

# 1. Стойки (4 шт.)
for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        box("post", (x, y, H/2), (post_size, post_size, H), gray, 0.8)

# 2. Перфорация на внутренних (лицевых) гранях стоек
for x in [-W/2, W/2]:
    x_dir = 1 if x < 0 else -1
    for y in [-D/2, D/2]:
        y_dir = 1 if y < 0 else -1
        for z in range(1, 36):
            z_pos = z * 0.1
            box("perf_x", (x + x_dir * (post_size/2 - 0.001), y, z_pos), (0.002, 0.025, 0.015), dark, 0.5)
            box("perf_y", (x, y + y_dir * (post_size/2 - 0.001), z_pos), (0.025, 0.002, 0.015), dark, 0.5)

# 3. Опорные пластины
for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        box("plate", (x, y, 0.01), (0.16, 0.16, 0.02), gray, 0.8)
        box("hole", (x + 0.05, y, 0.015), (0.02, 0.02, 0.025), dark, 0.5)
        box("hole", (x - 0.05, y, 0.015), (0.02, 0.02, 0.025), dark, 0.5)

# 4. Горизонтальные балки (вдоль глубины Y, профиль из 5-х элементов)
for x in [-W/2, W/2]:
    for z in [1.8, 3.4]:
        box("beam_web", (x, 0, z), (0.01, D - post_size, 0.10), red, 0.4)
        box("beam_fl_top", (x, 0, z + 0.05), (0.07, D - post_size, 0.01), red, 0.4)
        box("beam_fl_bot", (x, 0, z - 0.05), (0.07, D - post_size, 0.01), red, 0.4)
        box("beam_fl_top_edge", (x + 0.03, 0, z + 0.035), (0.01, D - post_size, 0.04), red, 0.4)
        box("beam_fl_bot_edge", (x + 0.03, 0, z - 0.035), (0.01, D - post_size, 0.04), red, 0.4)

# 5. Диагональные распорки (крестовины X) на левой, правой и задней гранях
for x in [-W/2, W/2]:
    beam("diag_side_top_1", (x, -D/2, 1.8), (x, D/2, 3.4), (0.04, 0.04), gray, 0.8)
    beam("diag_side_top_2", (x, D/2, 1.8), (x, -D/2, 3.4), (0.04, 0.04), gray, 0.8)
    beam("diag_side_bot_1", (x, -D/2, 0.2), (x, D/2, 1.8), (0.04, 0.04), gray, 0.8)
    beam("diag_side_bot_2", (x, D/2, 0.2), (x, -D/2, 1.8), (0.04, 0.04), gray, 0.8)

for y in [D/2]:
    beam("diag_back_top_1", (-W/2, y, 1.8), (W/2, y, 3.4), (0.04, 0.04), gray, 0.8)
    beam("diag_back_top_2", (W/2, y, 1.8), (-W/2, y, 3.4), (0.04, 0.04), gray, 0.8)
    beam("diag_back_bot_1", (-W/2, y, 0.2), (W/2, y, 1.8), (0.04, 0.04), gray, 0.8)
    beam("diag_back_bot_2", (W/2, y, 0.2), (-W/2, y, 1.8), (0.04, 0.04), gray, 0.8)

# 6. Крепежные кронштейны (компактные, на лицевой грани стоек)
for x in [-W/2, W/2]:
    x_dir = 1 if x < 0 else -1
    for y in [-D/2, D/2]:
        for z in [1.8, 3.4]:
            box("bracket", (x + x_dir * (post_size/2 + 0.005), y, z), (0.01, 0.05, 0.10), red, 0.4)