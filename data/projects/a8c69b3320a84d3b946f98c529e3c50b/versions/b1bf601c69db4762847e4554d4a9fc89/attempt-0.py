# Стеллажный каркас (одинарный пролёт)
# Система координат: X — ширина (2.7 м), Y — глубина (1.1 м), Z — вверх (4.0 м)

span_width  = 2.7
frame_depth = 1.1
height      = 4.0

yL = -frame_depth / 2.0
yR =  frame_depth / 2.0

x_front = -span_width / 2.0
x_back  =  span_width / 2.0

z_top = 3.8
z_mid = 2.0

w_u = 0.09
h_u = 0.07

W_B = 0.12
H_B = 0.14
D_B = 0.06

W_F = 0.15
D_F = 0.15
H_F = 0.012

col_post  = "#B0B5B8"
col_brace = "#A0A5A8"
col_beam  = "#D9481F"
col_base  = "#5A5F62"

# 1. Четыре вертикальные стойки (Rack_Frames)
for y in [yL, yR]:
    for x in [x_front, x_back]:
        box("Upright", (x, y, height/2.0), (w_u, h_u, height), col_post, 1.0)
        box("BasePlate", (x, y, H_F/2.0), (W_F, D_F, H_F), col_base, 0.3)

# 2. Диагональные связи ТОЛЬКО в боковых плоскостях (левая и правая рама)
#    Образуют X-образный зигзаг
for y in [yL, yR]:
    # Нижний ярус (X-образные)
    beam("Brace1", (x_front, y, 0.15), (x_back, y, 2.85), (0.035, 0.025), col_brace, 1.0)
    beam("Brace2", (x_back, y, 0.15), (x_front, y, 2.85), (0.035, 0.025), col_brace, 1.0)
    # Верхний ярус (X-образные)
    beam("Brace3", (x_front, y, 2.0), (x_back, y, 3.9), (0.035, 0.025), col_brace, 1.0)
    beam("Brace4", (x_back, y, 2.0), (x_front, y, 3.9), (0.035, 0.025), col_brace, 1.0)

# 3. Оранжевые балки (Rack_Beams)
len_beam = span_width + 0.12
for z in [z_top, z_mid]:
    for y in [yL, yR]:
        box("Beam", (0.0, y, z), (len_beam, D_B, H_B), col_beam, 0.1)