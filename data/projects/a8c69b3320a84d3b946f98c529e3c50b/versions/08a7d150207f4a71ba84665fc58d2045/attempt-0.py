steel = "#AAB0B5"
orange = "#D9481F"
dark = "#505558"

H = 3.9
HW = 2.7
HD = 1.1
SX = HW / 2.0
SY = HD / 2.0
Z1 = 2.0
Z2 = 3.8

for y in [-SY, SY]:
    for x in [-SX, SX]:
        box("post", (x, y, H / 2.0), (0.09, 0.07, H), steel, 0.8)
        box("base", (x, y, 0.035), (0.15, 0.15, 0.03), dark, 0.7)

for z in [0.5, 1.2, 1.9, 2.6, 3.3, 3.85]:
    for y in [-SY, SY]:
        box("h_link", (0, y, z), (2.62, 0.05, 0.04), steel, 0.8)

for y in [-SY, SY]:
    beam("db1", (-SX, y, 0.45), (SX, y, 1.35), (0.05, 0.04), dark, 0.7)
    beam("db2", (SX, y, 0.45), (-SX, y, 1.35), (0.05, 0.04), dark, 0.7)
    beam("db3", (-SX, y, 1.45), (SX, y, 2.35), (0.05, 0.04), dark, 0.7)
    beam("db4", (SX, y, 1.45), (-SX, y, 2.35), (0.05, 0.04), dark, 0.7)
    beam("db5", (-SX, y, 2.45), (SX, y, 3.35), (0.05, 0.04), dark, 0.7)
    beam("db6", (SX, y, 2.45), (-SX, y, 3.35), (0.05, 0.04), dark, 0.7)
    beam("db7", (-SX, y, 3.45), (SX, y, 3.85), (0.05, 0.04), dark, 0.7)
    beam("db8", (SX, y, 3.45), (-SX, y, 3.85), (0.05, 0.04), dark, 0.7)

for y in [-SY, SY]:
    beam("b1a", (-SX, y, Z1), (SX, y, Z1), (0.12, 0.08), orange, 0.3)
    beam("b1b", (-SX, y, Z1), (SX, y, Z1), (0.12, 0.08), orange, 0.3)
    beam("b2a", (-SX, y, Z2), (SX, y, Z2), (0.12, 0.08), orange, 0.3)
    beam("b2b", (-SX, y, Z2), (SX, y, Z2), (0.12, 0.08), orange, 0.3)

for z in [Z1, Z2]:
    for x in [-SX, SX]:
        beam("s1", (x, -SY, z), (x, SY, z), (0.12, 0.08), orange, 0.3)
        beam("s2", (x, -SY, z), (x, SY, z), (0.12, 0.08), orange, 0.3)

for z in [Z1, Z2]:
    box("clamp1", (-SX - 0.06, -SY, z), (0.1, 0.05, 0.12), orange, 0.3)
    box("clamp2", (-SX - 0.06, SY, z), (0.1, 0.05, 0.12), orange, 0.3)
    box("clamp3", (SX + 0.06, -SY, z), (0.1, 0.05, 0.12), orange, 0.3)
    box("clamp4", (SX + 0.06, SY, z), (0.1, 0.05, 0.12), orange, 0.3)
