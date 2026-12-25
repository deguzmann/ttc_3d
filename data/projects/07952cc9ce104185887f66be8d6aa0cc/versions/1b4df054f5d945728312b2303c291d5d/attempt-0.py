frame_gray = "#8A9298"
beam_orange = "#C84A20"
plate_color = "#7A8288"

H = 5.5
W = 2.7
D = 1.1

post_w = 0.05
post_d = 0.07

plate_w = 0.15
plate_d = 0.15
plate_h = 0.01

for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        box("post", (x, y, H/2), (post_w, post_d, H), frame_gray, 0.6)
        box("base_plate", (x, y, plate_h/2), (plate_w, plate_d, plate_h), plate_color, 0.7)

for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        for i in range(18):
            z = 0.3 + i * 0.28
            box("perf", (x, y - D/2, z), (0.02, 0.005, 0.02), "#4A5258", 0.8)
            box("perf", (x, y + D/2, z), (0.02, 0.005, 0.02), "#4A5258", 0.8)
            box("perf", (x - W/2, y, z), (0.005, 0.02, 0.02), "#4A5258", 0.8)
            box("perf", (x + W/2, y, z), (0.005, 0.02, 0.02), "#4A5258", 0.8)

for z in [2.75, 5.2]:
    for y in [-D/2, D/2]:
        box("load_beam", (0, y, z), (W - post_w, 0.08, 0.12), beam_orange, 0.4)

for x in [-W/2, W/2]:
    for i in range(5):
        z1 = 0.2 + i * 1.0
        z2 = z1 + 1.0
        if i % 2 == 0:
            y1 = -D/2
            y2 = D/2
        else:
            y1 = D/2
            y2 = -D/2
        beam("diag", (x, y1, z1), (x, y2, z2), (0.03, 0.03), frame_gray, 0.6)