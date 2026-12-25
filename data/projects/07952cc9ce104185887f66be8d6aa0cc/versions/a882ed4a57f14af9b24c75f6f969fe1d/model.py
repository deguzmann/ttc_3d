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

frame_z = [0.3, 2.8, 5.3]

for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        box("post", (x, y, H/2), (post_w, post_d, H), frame_gray, 0.6)
        box("base_plate", (x, y, plate_h/2), (plate_w, plate_d, plate_h), plate_color, 0.7)

for z in frame_z:
    for y in [-D/2, D/2]:
        box("horiz_beam", (0, y, z), (W - post_w, 0.04, 0.04), frame_gray, 0.6)
    for x in [-W/2, W/2]:
        box("depth_beam", (x, 0, z), (0.04, D - post_d, 0.04), frame_gray, 0.6)

for z in [1.55, 4.05]:
    for y in [-D/2, D/2]:
        box("load_beam", (0, y, z), (W - post_w, 0.08, 0.12), beam_orange, 0.4)

for x in [-W/2, W/2]:
    for i in range(len(frame_z) - 1):
        z1 = frame_z[i]
        z2 = frame_z[i+1]
        if i % 2 == 0:
            y1 = -D/2
            y2 = D/2
        else:
            y1 = D/2
            y2 = -D/2
        beam("diag", (x, y1, z1), (x, y2, z2), (0.03, 0.03), frame_gray, 0.6)