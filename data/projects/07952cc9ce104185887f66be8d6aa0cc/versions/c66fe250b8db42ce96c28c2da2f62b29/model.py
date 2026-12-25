# Стеллаж 4 уровня, 2 пролёта, 3 секции
# Профиль стоек C80x60, балки C100x50, раскосы полоса 40x4

# Цвета
clr_post = "#4A6A8A"
clr_beam = "#D04828"
clr_brace = "#6A6A6A"
clr_plate = "#5A5A5A"

# Параметры
n_bays = 2
n_frames = 3
bay_w = 1.5
frame_d = 0.8
lvl_h = 0.8
n_lvls = 4
rack_h = n_lvls * lvl_h
post_w = 0.08
post_d = 0.06
beam_w = 0.10
beam_d = 0.05
plate_s = 0.15
plate_t = 0.01
brace_w = 0.04
brace_t = 0.005

# Стойки
for fi in range(n_frames):
    fx = fi * bay_w
    for si in range(2):
        sy = si * frame_d - frame_d / 2
        box("post", (fx, sy, rack_h / 2), (post_w, post_d, rack_h), clr_post, 0.5)

# Балки по горизонтали
for li in range(n_lvls):
    z = (li + 1) * lvl_h
    for fi in range(n_frames):
        fx = fi * bay_w
        for si in range(2):
            sy = si * frame_d - frame_d / 2
            box("beam", (fx, sy, z), (beam_w, beam_d, beam_w), clr_beam, 0.4)
    for bi in range(n_bays):
        bx = bi * bay_w + bay_w / 2
        for si in range(2):
            sy = si * frame_d - frame_d / 2
            box("beam", (bx, sy, z), (bay_w - post_w, beam_d, beam_w), clr_beam, 0.4)

# Балки поперечные (глубина)
for li in range(n_lvls):
    z = (li + 1) * lvl_h
    for fi in range(n_frames):
        fx = fi * bay_w
        box("beam", (fx, 0, z), (beam_w, frame_d - post_d, beam_w), clr_beam, 0.4)

# Диагональные раскосы — крест в каждой ячейке
for bi in range(n_bays):
    x1 = bi * bay_w + post_w / 2
    x2 = (bi + 1) * bay_w - post_w / 2
    for si in range(2):
        sy = si * frame_d - frame_d / 2
        for li in range(n_lvls):
            z1 = li * lvl_h + beam_w / 2
            z2 = (li + 1) * lvl_h - beam_w / 2
            beam("brace", (x1, sy, z1), (x2, sy, z2), (brace_w, brace_t), clr_brace, 0.5)
            beam("brace", (x2, sy, z1), (x1, sy, z2), (brace_w, brace_t), clr_brace, 0.5)

# Опорные пластины
for fi in range(n_frames):
    fx = fi * bay_w
    for si in range(2):
        sy = si * frame_d - frame_d / 2
        box("plate", (fx, sy, plate_t / 2), (plate_s, plate_s, plate_t), clr_plate, 0.6)

# Полки (настил)
for li in range(n_lvls):
    z = (li + 1) * lvl_h + beam_w / 2 + 0.005
    for bi in range(n_bays):
        bx = bi * bay_w + bay_w / 2
        box("shelf", (bx, 0, z), (bay_w - post_w - 0.02, frame_d - 0.02, 0.01), "#8B7355", 0.1)
