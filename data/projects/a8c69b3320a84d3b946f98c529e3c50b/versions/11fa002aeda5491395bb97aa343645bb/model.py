gray = "#888F95"
silver = "#B9BCC0"
orange = "#C94C20"
blue = "#3E7095"
up = 0.03
depth = 1.2
post_x = [-1.4, 1.4]
post_y = [-0.5, 0.5]
total_h = 2.5

# 1. Posts and Base Plates
for x in post_x:
    for y in post_y:
        box("base_plate", (x, y, 0.015), (0.24, 0.24, 0.03), blue, 0.65)
        box("post", (x, y, total_h/2), (up, up, total_h), gray, 0.75)

# 2. Orange Beams (Top and Middle levels)
beam_zs = [1.2, 2.35]
for z in beam_zs:
    for x in post_x:
        beam("beam", (x, post_y[0], z), (x, post_y[1], z), (0.14, 0.10), orange, 0.4)

# 3. Orange Brackets (Fasteners where beams meet posts)
for z in beam_zs:
    for x in post_x:
        for y in post_y:
            box("bracket", (x, y, z), (0.15, 0.10, 0.08), orange, 0.4)

# 4. Diagonal Braces (Silver/Steel W-pattern)
# The braces are on the outer faces (x = min/max post_x)
brace_xs = [post_x[0], post_x[1]]

# 4a. Bottom Horizontal Member
for x in brace_xs:
    beam("bottom_beam", (x, post_y[0], 0.03), (x, post_y[1], 0.03), (0.05, 0.05), silver, 0.85)

# 4b. W-Pattern Diagonals (Left Face y=-0.5, Right Face y=0.5)
for y in post_y:
    for x in brace_xs:
        # 1st segment: floor to middle beam (pointing inwards)
        target_y = post_y[1] if y == post_y[0] else post_y[0]
        beam("brace_up", (x, y, 0.03), (x, target_y, 1.2), (0.04, 0.04), silver, 0.85)
        
        # 2nd segment: middle beam to mid-point (pointing outwards)
        mid_y = 0.0
        beam("brace_mid", (x, target_y, 1.2), (x, mid_y, 1.8), (0.04, 0.04), silver, 0.85)
        
        # 3rd segment: mid-point to top beam (pointing inwards)
        beam("brace_up2", (x, mid_y, 1.8), (x, y, 2.35), (0.04, 0.04), silver, 0.85)
        
        # 4th segment: top beam to mid-point (pointing outwards)
        beam("brace_mid2", (x, y, 2.35), (x, mid_y, 1.8), (0.04, 0.04), silver, 0.85)