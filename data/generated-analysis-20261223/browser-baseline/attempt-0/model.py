gray = "#909090"
red = "#C84A20"
H = 3.0
W = 1.0
D = 1.1
pw = 0.08
pd = 0.07
for x in [-W/2, W/2]:
    for y in [-D/2, D/2]:
        box("post", (x, y, H/2), (pw, pd, H), gray, 0.6)
        box("foot", (x, y, 0.01), (0.15, 0.15, 0.02), gray, 0.6)
for x in [-W/2, W/2]:
    box("diag1", (x, 0, H/2), (0.04, sqrt(D*D + H*H), 0.04), gray, 0.6)
    box("diag2", (x, 0, H/2), (0.04, sqrt(D*D + H*H), 0.04), gray, 0.6)
for z in [1.0, 2.5]:
    for y in [-D/2, D/2]:
        box("beam", (0, y, z), (W, 0.08, 0.12), red, 0.4)
