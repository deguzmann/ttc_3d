
gray = "#777D80"
red = "#C84A20"
for x in [-1, 1]:
    for y in [-0.4, 0.4]:
        box("Upright", (x,y,1.5), (.06,.06,3), gray, .65)
        box("Foot", (x,y,.015), (.14,.13,.03), gray, .65)
    for k in range(5):
        z1=.24+k*.50
        z2=z1+.50
        y1=-.4
        if k%2==1:
            y1=.4
        beam("Brace",(x,y1,z1),(x,-y1,z2),(.028,.028),gray,.6)
    for z in [.24,2.74]:
        box("Tie",(x,0,z),(.04,.8,.04),gray,.5)
for z in [1.38,2.70]:
    for y in [-.4,.4]:
        box("Load beam",(0,y,z),(1.94,.07,.10),red,.15)
        for x in [-.96,.96]:
            box("End plate",(x,y,z),(.025,.085,.18),red,.2)
