gray = "#828A90"
orange = "#C94C20"
silver = "#B9BCC0"
blue = "#3E7095"
tube = 0.04
up = 0.03
depth = 1.1
post_x = [-0.85, 0.85]
post_y = [-0.5, 0.5]
total_h = 2.5
level_z = [0.0, 0.95, 1.65, 2.45]
for x in post_x:
    for y in post_y:
        box("base_plate", (x,y,0.012), (0.20,0.20,0.024), blue, 0.7)
        box("post", (x,y,total_h/2), (up,up,total_h), gray, 0.65)
for i in range(0, len(level_z)-1):
    z1 = level_z[i]
    z2 = level_z[i+1]
    for x in post_x:
        for y in post_y:
            box("bracket_l", (x-0.04,y,z1+0.03), (0.02,0.05,0.08), orange, 0.3)
            box("bracket_r", (x+0.04,y,z1+0.03), (0.02,0.05,0.08), orange, 0.3)
for i in range(0, len(level_z)-1):
    z = (level_z[i]+level_z[i+1])/2
    for x in post_x:
        beam("beam", (x,-0.55,z), (x,0.55,z), (0.12,0.09), orange, 0.35)
for i in range(0, len(level_z)-1):
    zb = level_z[i]
    zt = level_z[i+1]
    for x in post_x:
        for y in post_y:
            beam("brace1", (x,y,zt), (x,y,zb), (0.025,0.025), silver, 0.9)
            beam("brace2", (x+0.12,y,zt), (x-0.12,y,zb), (0.025,0.025), silver, 0.9)