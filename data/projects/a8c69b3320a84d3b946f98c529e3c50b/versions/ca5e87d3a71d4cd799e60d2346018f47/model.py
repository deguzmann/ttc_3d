gray = "#8C9094"
orange = "#C43E28"
blue = "#5A7B8A"
silver = "#A8ABAF"
total_h = 3.0
post_x = [-1.15, 1.15]
post_y = [-0.4, 0.4]
up = 0.03

# Стойки (posts)
for x in post_x:
    for y in post_y:
        box("post", (x, y, total_h/2), (up, up, total_h), gray, 0.75)

# Перфорация (holes) - имитация
for x in post_x:
    for y in post_y:
        for i in range(15):
            z = 0.35 + i * 0.15
            box("hole", (x, y, z), (0.005, 0.005, 0.012), "#222222", 0.1)

# Основания (base plates)
for x in post_x:
    for y in post_y:
        box("base", (x, y, 0.015), (0.22, 0.22, 0.03), blue, 0.65)

# Балки (beams)
# Средний ярус (1.4 м): полный прямоугольник (X и Y)
beam_z1 = 1.4
for y in post_y:
    beam("beam_x1", (post_x[0], y, beam_z1), (post_x[1], y, beam_z1), (0.14, 0.10), orange, 0.4)
for x in post_x:
    beam("beam_y1", (x, post_y[0], beam_z1), (x, post_y[1], beam_z1), (0.14, 0.10), orange, 0.4)

# Верхний ярус (2.7 м): только длинные стороны (X)
beam_z2 = 2.7
for y in post_y:
    beam("beam_x2", (post_x[0], y, beam_z2), (post_x[1], y, beam_z2), (0.14, 0.10), orange, 0.4)

# Диагональные раскосы (braces) - 5 штук, чередующиеся
brace_xs = [post_x[0], post_x[1]]
for x in brace_xs:
    points = [0.3, 0.81, 1.32, 1.83, 2.34, 2.85]
    for i in range(5):
        y1 = post_y[0] if i % 2 == 0 else post_y[1]
        y2 = post_y[1] if i % 2 == 0 else post_y[0]
        z1 = points[i]
        z2 = points[i+1]
        beam("brace", (x, y1, z1), (x, y2, z2), (0.04, 0.04), silver, 0.85)