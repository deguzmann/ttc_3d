silver = "#A8ACB0"
zinc = "#B4B7BC"
red = "#D14524"
silver_metal = 0.7
red_metal = 0.6

H = 4.5
d = 2.5
w = 1.2
up = H

# 1. Base plates (flanges)
for y in [-0.6, 0.6]:
    for x in [-d/2, d/2]:
        box("base_plate", (x, y, 0.01), (0.3, 0.3, 0.02), zinc, 0.8)

# 2. Uprights (vertical posts)
for y in [-0.6, 0.6]:
    for x in [-d/2, d/2]:
        box("upright", (x, y, up/2), (0.09, 0.09, up), silver, silver_metal)

# 3. Beams (orange double-channel)
beam_levels = [1.8, 3.6]
beam_ys = [-0.6, 0.6]

for by in beam_ys:
    for bz in beam_levels:
        for off in [-0.04, 0.04]:
            beam("beam_ch1", (-d/2, by+off, bz), (d/2, by+off, bz), (0.1, 0.08), red, red_metal)
            box("lock_l", (-d/2, by+off, bz), (0.05, 0.16, 0.18), red, 0.4)
            box("lock_r", (d/2, by+off, bz), (0.05, 0.16, 0.18), red, 0.4)

# 4. Bracing (silver diagonals)
brace_y = [-0.6, 0.6]
for yy in brace_y:
    # Top level: X shape
    beam("brace1", (-d/2, yy, 1.8), (d/2, yy, 3.6), (0.05, 0.05), zinc, 0.8)
    beam("brace2", (d/2, yy, 1.8), (-d/2, yy, 3.6), (0.05, 0.05), zinc, 0.8)
    # Bottom level: X shape
    beam("brace3", (-d/2, yy, 0.2), (d/2, yy, 1.8), (0.05, 0.05), zinc, 0.8)
    beam("brace4", (d/2, yy, 0.2), (-d/2, yy, 1.8), (0.05, 0.05), zinc, 0.8)