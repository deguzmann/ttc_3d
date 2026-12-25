gray = "#888F95"
silver = "#B9BCC0"
orange = "#C94C20"
steel = "#707578"
up = 0.03
depth = 1.2
post_x = [-1.4, 1.4]
post_y = [-0.5, 0.5]
total_h = 2.5

# 1. Posts and Base Plates
for x in post_x:
    for y in post_y:
        # Base Plate (Steel/Gray as per photo, not blue)
        box("base_plate", (x, y, 0.015), (0.24, 0.24, 0.03), steel, 0.65)
        # Main Post (Gray with simulated perforation)
        box("post", (x, y, total_h/2), (up, up, total_h), gray, 0.75)
        # Simulate perforated profile with a slightly wider core (Silver)
        box("post_core", (x, y, total_h/2), (up * 1.1, up * 1.1, total_h * 0.98), silver, 0.85)

# 2. Orange Beams (Horizontal lines across the rack - along X axis)
# Left and Right pairs, connecting posts in X direction
beam_zs = [1.2, 2.35]
for z in beam_zs:
    # Left beam (y = -0.5, connecting x=-1.4 to x=1.4)
    beam("beam_left", (post_x[0], post_y[0], z), (post_x[1], post_y[0], z), (0.14, 0.10), orange, 0.4)
    # Right beam (y = 0.5, connecting x=-1.4 to x=1.4)
    beam("beam_right", (post_x[0], post_y[1], z), (post_x[1], post_y[1], z), (0.14, 0.10), orange, 0.4)

# 3. Orange Brackets (Fasteners where beams meet posts)
for z in beam_zs:
    for x in post_x:
        for y in post_y:
            box("bracket", (x, y, z), (0.15, 0.10, 0.08), orange, 0.4)

# 4. Diagonal Braces (Silver/Steel X-pattern on outer faces)
# Faces: Left (y = -0.5) and Right (y = 0.5)

# 4a. Bottom Horizontal Member (connecting posts on the face)
for y in post_y:
    beam("bottom_beam", (post_x[0], y, 0.03), (post_x[1], y, 0.03), (0.05, 0.05), silver, 0.85)

# 4b. X-Pattern Diagonals
# The braces form a large X from base to top on each side face
for y in post_y:
    # 1. Left-to-Right diagonal (from base to top) 
    beam("brace_diag_1", (post_x[0], y, 0.03), (post_x[1], y, total_h), (0.04, 0.04), silver, 0.85)
    # 2. Right-to-Left diagonal (from base to top)
    beam("brace_diag_2", (post_x[1], y, 0.03), (post_x[0], y, total_h), (0.04, 0.04), silver, 0.85)