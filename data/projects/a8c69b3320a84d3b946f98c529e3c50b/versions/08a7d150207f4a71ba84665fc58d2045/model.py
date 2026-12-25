steel = "#B0B5B8"
orange = "#D9481F"
dark = "#505558"
white = "#F0F0F0"

H = 3.9
HW = 2.7
HD = 1.1
SX = HW / 2.0
SY = HD / 2.0
Z1 = 2.0
Z2 = 3.8

# Post positions (front-back, left-right)
for y in [-SY, SY]:
    for x in [-SX, SX]:
        # Main post body
        box("post", (x, y, H / 2.0), (0.09, 0.07, H), steel, 0.8)
        # Footplate
        box("base", (x, y, 0.025), (0.16, 0.16, 0.025), dark, 0.7)
        # Footplate holes (simulated with small dark boxes on top surface)
        for fx in [-0.05, 0.05]:
            for fy in [-0.05, 0.05]:
                box("hole", (x + fx, y + fy, 0.038), (0.015, 0.015, 0.005), dark, 0.7)

# Perforation simulation on posts (vertical rows of small slots)
# Slots on the front face (x offset) and back face of each post
for x in [-SX, SX]:
    for y in [-SY, SY]:
        for i in range(0, 14):
            zz = 0.4 + i * 0.24
            if zz > 3.6:
                break
            # Front face slots (visible from outside of the rack frame)
            # The posts are 0.07 deep in Y. We place thin dark strips on the Y-surfaces
            if y == -SY:
                # Front posts: slots on the -Y face and +Y face
                box("slot_f", (x, -SY - 0.036, zz), (0.006, 0.005, 0.03), dark, 0.6)
                box("slot_b", (x, -SY + 0.036, zz), (0.006, 0.005, 0.03), dark, 0.6)
            else:
                box("slot_f", (x, SY - 0.036, zz), (0.006, 0.005, 0.03), dark, 0.6)
                box("slot_b", (x, SY + 0.036, zz), (0.006, 0.005, 0.03), dark, 0.6)

# White label strips on posts
for x in [-SX, SX]:
    for y in [-SY, SY]:
        # Lower label near mid-height
        box("label_lo", (x, y, 1.95), (0.06, 0.008, 0.12), white, 0.1)
        # Upper label near top
        box("label_hi", (x, y, 3.55), (0.06, 0.008, 0.12), white, 0.1)

# Frame bracing: diagonal and horizontal members on both side frames (front and back)
# Each frame has 2 posts, width = HW = 2.7. Bracing in 3 levels.
for y in [-SY, SY]:
    # Horizontal braces at intermediate heights
    for z in [0.65, 1.35, 2.55, 3.25]:
        beam("h_br", (-SX, y, z), (SX, y, z), (0.035, 0.035), steel, 0.85)
    # Diagonal X-braces: level 1 (0.2 - 0.65 to 1.35), level 2 (1.35-2.55), level 3 (2.55-3.25)
    beam("d1a", (-SX, y, 0.25), (0, y, 0.95), (0.035, 0.035), dark, 0.7)
    beam("d1b", (0, y, 0.95), (SX, y, 0.25), (0.035, 0.035), dark, 0.7)
    beam("d2a", (-SX, y, 1.45), (0, y, 2.15), (0.035, 0.035), dark, 0.7)
    beam("d2b", (0, y, 2.15), (SX, y, 1.45), (0.035, 0.035), dark, 0.7)
    beam("d3a", (-SX, y, 2.65), (0, y, 3.35), (0.035, 0.035), dark, 0.7)
    beam("d3b", (0, y, 3.35), (SX, y, 2.65), (0.035, 0.035), dark, 0.7)
    # Additional Z-pattern braces (reverse diagonals)
    beam("d1c", (-SX, y, 0.95), (0, y, 0.25), (0.035, 0.035), dark, 0.7)
    beam("d1d", (0, y, 0.25), (SX, y, 0.95), (0.035, 0.035), dark, 0.7)
    beam("d2c", (-SX, y, 2.15), (0, y, 1.45), (0.035, 0.035), dark, 0.7)
    beam("d2d", (0, y, 1.45), (SX, y, 2.15), (0.035, 0.035), dark, 0.7)
    beam("d3c", (-SX, y, 3.35), (0, y, 2.65), (0.035, 0.035), dark, 0.7)
    beam("d3d", (0, y, 2.65), (SX, y, 3.35), (0.035, 0.035), dark, 0.7)

# Horizontal beams (orange) at Z1 and Z2 levels
# Each level has 2 beams (front and back) spanning X direction
for y in [-SY, SY]:
    for z in [Z1, Z2]:
        # Main beam body - box profile 100x70mm
        box("beam_main", (0, y, z), (HW + 0.1, 0.09, 0.10), orange, 0.3)
        # Step/profile detail: two horizontal flanges top and bottom for box profile look
        box("beam_top", (0, y, z + 0.052), (HW + 0.1, 0.11, 0.015), orange, 0.3)
        box("beam_bot", (0, y, z - 0.052), (HW + 0.1, 0.11, 0.015), orange, 0.3)
        # Ribbed structure: 4 vertical stiffeners along the beam
        for ix in range(0, 5):
            xx = -HW / 2.0 + 0.15 + ix * 0.6
            box("rib", (xx, y, z), (0.025, 0.095, 0.095), orange, 0.3)

# Cross supports (orange) connecting front and back beams at both levels
# At each level, 2 cross supports at x = -SX/2 and x = +SX/2
for z in [Z1, Z2]:
    for x in [-0.675, 0.675]:
        beam("cross", (x, -SY, z), (x, SY, z), (0.08, 0.07), orange, 0.3)
        # Cross beam top/bottom flanges
        box("cross_top", (x, 0, z + 0.038), (0.08, HD, 0.012), orange, 0.3)
        box("cross_bot", (x, 0, z - 0.038), (0.08, HD, 0.012), orange, 0.3)

# Beam end clamps (orange/red connectors) at post-beam junctions
# Each beam end has a clamp block. 4 posts x 2 levels = 8 clamps total.
for x in [-SX, SX]:
    for y in [-SY, SY]:
        for z in [Z1, Z2]:
            # Clamp on post side, offset slightly outward in X
            cx = x - 0.045 if x < 0 else x + 0.045
            box("clamp", (cx, y, z), (0.05, 0.08, 0.11), orange, 0.2)
            # Inner connector tongue
            box("tongue", (x + (0.03 if x < 0 else -0.03), y, z), (0.04, 0.06, 0.09), dark, 0.5)