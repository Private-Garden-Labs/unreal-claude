"""Box-bed throws. The existing folded rug and its binding stay beneath each one."""
from math import cos,sin,exp
from Hamlet.joinery import add,sub,unit,cross,colour,tint,mix,X
from Hamlet.handwork import cord,patch


# Face yarn, crossing yarn, light ticking, narrow overcheck and undyed wool.
DYES=tuple(tuple(map(colour,row)) for row in (
    ("53645e","73867c","b7a785","9b5442","d5c7aa"),    # Greenbank
    ("5b687c","3d4b5c","afaca0","934b41","d9cdb9"),    # Millers Row
    ("845448","a0745b","c99e6e","4e6361","d1b998")))   # Toll House


def limit(v):
    return min(1.,max(0.,v))


def knot(x,y,owner):
    """Supported wool, including an overhang beyond the bed rails and footboard."""
    side=abs(y)
    phase=owner*2.08
    flank=limit(1.-(side/.61)**2)
    height=.103+.107*flank
    # Lower edge of the foot fold and drop on the two long sides. The return
    # has to clear the original folded patchwork and its protruding bindings.
    along=limit((-x-1.024)/.132)
    across=limit((side-.612)/.083)
    front=limit((x-.487)/.083)
    # Shoulders, arms at rest, hips, two low knees and the ridge at the toes.
    mass=.083*exp(-((x+.827)*8.4)**2-((side-.15)*9.1)**2)
    mass+=.055*exp(-((x+.405)*5.55)**2-((side-.127)*9.)**2)
    mass-=.025*exp(-((x+.56)*3.1)**2-(y*12.)**2)
    mass+=.073*exp(-((x-.227)*4.65)**2-(y*4.)**2)
    mass+=.055*exp(-((x-.125)*3.0)**2-((side-.239)*10.8)**2)
    # Tension runs diagonally from the high knee toward the selvage. Add
    # narrower gathering folds around the turned edge at the shoulders.
    slack=.011*sin(19.*x+9.*y+phase)+.008*cos(26.*x-16.*y+phase*.47)
    slack+=.006*sin(37.*y+3.*x+.84*cos(9.*x)+phase)
    slack+=.006*sin(52.*x+11.*y+.841*cos(8.*y+phase))
    slack+=.011*sin(73.*y+11.*x+phase)*exp(-((x-.383)*4.3)**2)
    height+=(mass+slack)*flank
    height+=.041*exp(-((x-.428)*26.)**2)*(.48+.52*flank)
    height-=.065*front**2
    # Keep a generous furrow for the chin, with the wool still meeting the
    # neck on the pillow. The two sides of the hem fall over the rails.
    height-=.014*exp(-((x-.497)*14.)**2-(y*10.)**2)
    fall=.309*across**2.65
    height-=fall+.242*along**3.8*(1.-fall/.343)
    ridge=.5+.5*cos(35.*x+phase)
    height+=.023*across**2*(ridge-.9)+.018*along**2*sin(y*13.)
    dx=(.011*sin(y*12.+phase)+.005*sin(y*18.+x*4.))*flank
    dx+=.01*along*.8*cos(21.*y+phase)
    dy=.007*sin(x*18.+phase)+.003*cos(x*8.)
    dy+=.009*across**2*sin(31.*x+phase)
    return (x+dx,y+dy,height)


def threads(owner,i,j,x,y):
    base,warp,tick,red,cream=DYES[owner]
    # Warp and weft cross independently. Colours are baked into the cloth,
    # leaving one shared material, with no runtime texture or shader changes.
    if owner==0:
        c=mix(base,warp,.49*int(j%6<3)+.19*int(i%10<4))
        if j%12==1: c=mix(c,tick,.28)
        if i%12==2: c=mix(c,tick,.23)
    elif owner==1:
        c=mix(base,warp,.43*int(i%9<4)+.43*int(j%9<4))
        if i%9==4 or j%9==4: c=mix(c,tick,.47)
        if i%9==7 or j%9==7: c=mix(c,red,.71)
    else:
        c=mix(base,warp,.46*int(i%6<3)+.46*int(j%6<3))
        if j%12==1 or i%12==1: c=mix(c,red,.57)
        if j%6==5: c=mix(c,tick,.23)
    if -.97<x<-.935 or -.852<x<-.812: c=red
    if -.935<=x<-.879: c=tick
    if .353<x<.386: c=red
    if x>=.386: c=mix(cream,tick,.4)
    if .412<x<.433 or .486<x<.502: c=red
    if abs(y)>.611: c=mix(c,warp,.27)
    return c


def quilt(m,owner):
    # Work in unfolded coordinates in metres. The perimeter is still under
    # tension even where it bends almost vertically around the timber rails.
    rows=(-1.156,-1.131,-1.095,-1.063,-1.03,-.996,-.966,-.947,-.924,-.895,-.868,
          -.840,-.822)+tuple(-.795+.031*j for j in range(38))+(
          .367,.384,.397,.416,.428,.442,.453,.468,.482,.499,.513,.529,.545,.562,.57)
    widths=tuple(-.695+j*.03159 for j in range(45))

    def point(x,y):
        p=knot(x,y,owner)
        normal=unit(cross(sub(knot(x+.003,y,owner),knot(x-.003,y,owner)),
                          sub(knot(x,y+.003,owner),knot(x,y-.003,owner))))
        return p,normal,(x-.61*max(0.,-x-.998),-y),(
             .867+.13*normal[2]+.051*sin(27.*x+11.*y)+.028*cos(55.*y)+.016*sin(91.*x+33.*y))
    grid=[[point(x,y) for y in widths] for x in rows]
    for i,x in enumerate(rows[:-1]):
        for j,y in enumerate(widths[:-1]):
            items=[grid[a][b] for a,b in ((i,j),(i+1,j),(i+1,j+1),(i,j+1))]
            points,normals,uv,shade=zip(*items)
            yarn=threads(owner,i,j,(x+rows[i+1])*.5,(y+widths[j+1])*.5)
            patch(m,"cloth",points,[tint(yarn,g) for g in shade],normals,uv)

    # Close all four edges. Even a crouched visitor can see the foot edge
    # from below. A soft binding rope finishes the fold next to the pillow.
    def bind(row,shade):
        for a,b in zip(row,row[1:]):
            p,q=a[0],b[0]
            m.face("cloth",[q,p,(p[0],p[1],-.366),(q[0],q[1],-.366)],shade)
    bind(grid[-1],tint(DYES[owner][-1],.68))
    bind(list(reversed(grid[0])),tint(DYES[owner][0],.69))
    bind([r[0] for r in grid],tint(DYES[owner][0],.74))
    bind([r[-1] for r in reversed(grid)],tint(DYES[owner][0],.74))
    cord(m,[add(r[0],(0.,0.,.002)) for r in grid[-6][2:-2]],
         .006,DYES[owner][-1],reference=X,sides=6,profile=.66)
