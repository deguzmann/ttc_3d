gray = "#888F95"
silver = "#B9BCC0"
orange = "#C94C20"
steel = "#707578"
up = 0.03
depth = 1.2
post_x = [-1.4, 1.4]
post_y = [-0.5, 0.5]
total_h = 2.5

# 1. Posts and Base Plates (Corrected base plate color to steel)
for x in post_x:
    for y in post_y:
        box("base_plate", (x, y, 0.015), (0.24, 0.24, 0.03), steel, 0.65)
        # Main post
        box("post", (x, y, total_h/2), (up, up, total_h), gray, 0.75)
        # Simulate perforated profile with a slightly wider core
        box("post_core", (x, y, total_h/2), (up * 1.2, up * 1.2, total_h * 0.98), silver, 0.85)

# 2. Orange Beams (Connecting posts in X-axis at two levels)
# Left pair and Right pair as observed on photo
beam_zs = [1.2, 2.35]
for z in beam_zs:
    # Left beam (x = -1.4)
    beam("beam_left", (post_x[0], post_y[0], z), (post_x[0], post_y[1], z), (0.14, 0.10), orange, 0.4)
    # Right beam (x = 1.4)
    beam("beam_right", (post_x[1], post_y[0], z), (post_x[1], post_y[1], z), (0.14, 0.10), orange, 0.4)

# 3. Orange Brackets (Fasteners where beams meet posts)
for z in beam_zs:
    for x in post_x:
        for y in post_y:
            box("bracket", (x, y, z), (0.15, 0.10, 0.08), orange, 0.4)

# 4. Diagonal Braces (Silver/Steel X-pattern on outer faces)
# Faces: Left (y = -0.5) and Right (y = 0.5)
brace_xs = [post_x[0], post_x[1]]

# 4a. Bottom Horizontal Member (connecting posts on the face)
for x in brace_xs:
    beam("bottom_beam", (x, post_y[0], 0.03), (x, post_y[1], 0.03), (0.05, 0.05), silver, 0.85)

# 4b. X-Pattern Diagonals
for y in post_y:
    for x in brace_xs:
        target_y = post_y[1] if y == post_y[0] else post_y[0]
        # Lower X: from base to middle beam
        # 1. Left-to-Right
        beam("brace_lower_1", (x, y, 0.03), (x, target_y, 1.2), (0.04, 0.04), silver, 0.85)
        # 2. Right-to-Left
        beam("brace_lower_2", (x, target_y, 0.03), (x, y, 1.2), (0.04, 0.04), silver, 0.85)
        
        # Upper X: from middle beam to top beam
        # 3. Left-to-Right
        beam("brace_upper_1", (x, y, 1.2), (x, target_y, 2.35), (0.04, 0.04), silver, 0.85)
        # 4. Right-to-Left
        beam("brace_upper_2", (x, target_y, 1.2), (x, y, 2.35), (0.04, 0.04), silver, 0.85)