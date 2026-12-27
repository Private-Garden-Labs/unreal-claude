"""Tools of the Mere. The landed fish share SwimEffects' silver bream sections.

The hoop net and pot are open at the throat, with a second smaller non-return
funnel. All strands are small faceted ropes rather than alpha-cut curtains.
"""
from math import cos, sin, tau
from Hamlet.handwork import cord
from Hamlet.joinery import (X,Y,Z,OAK,OILED,ASH,DRIFT,SMOKED,IRON,BRASS,RED,
                            add,mul,colour,mix,tint,cross,sub,unit)

SLICES=((14,.24,.43,0),(12,1.39,2.1,.08),(9,2.28,3.54,.32),
        (4,2.94,4.59,.48),(-.5,2.81,4.61,.38),(-4.9,1.87,3.16,.27),
        (-9,.83,1.72,.17),(-12,.52,1.09,.22))
FRESH=tuple(map(colour,"adbea2 62847f 2c4f4f 1b3a42 2c4f4f 62847f adbea2 8db7b5 b3cdbb c1cfb5 b3cdbb 8db7b5".split()))
KIPPER=tuple(map(colour,"c88e49 a8622c 754120 563220 754120 a8622c c88e49 dbab58 d9b975 e0bd7d d9b975 dbab58".split()))
TWINE=colour("ac966f")
TAR=colour("534f40")


def bream(m,centre,s,smoked=False,hanging=True):
    """Head-up through the jaw, or laid on its left side on a filleting board."""
    palette=KIPPER if smoked else FRESH
    gain=m.rng.uniform(.78,1.12)
    def at(u,y,z):
        p=(-y,-z,u) if hanging else (u,-z,y)
        return add(centre,mul(p,s*.01))
    def ring(j,k):
        u,r,h,d=SLICES[j]
        return at(u,r*cos(k*tau/12),d+h*sin(k*tau/12))
    def fin(points,rgb):
        col=tint(mix(colour(rgb),palette[1],.79 if smoked else .1),gain)
        for side in (-1,1):
            m.face("plain",[at(*q) for q in points[::side]],col)
    for k in range(12):
        # The ring runs from +side to +dorsal around +length. Traverse
        # tailward before going around the ring for outward normals.
        for j in range(1,len(SLICES)):
            a,b,c,d=ring(j-1,k),ring(j,k),ring(j,k+1),ring(j-1,k+1)
            m.face("plain",[a,b,c,d],tint(palette[k],gain))
        m.face("plain",[at(14.24,0.,0.),ring(0,k),ring(0,k+1)],palette[0])
        m.face("plain",[at(-12.2,0.,.22),ring(-1,k+1),ring(-1,k)],palette[3])
    fin([(6,0,4.42),(1,0,6.65),(-5,0,4.81),(-8,0,1.83)],"355b5c")
    for g in (-1,1):
        fin([(-11,0,1.15*g),(-18,0,5.46*g),(-17,0,2.72*g),(-14.65,0,0)],"466654")
        fin([(-11,0,1.15*g),(-14.65,0,0),(-11,0,0)],"335650")
        fin([(5,2.96*g,.2),(-2,4.36*g,-2.62),(.3,3*g,-.23)],"567053")
        if not hanging and g==-1:
            continue
        eye=at(10.21,2.14*g,1.28)
        def iris(j,r):
            angle=tau*j/8
            return at(10.21+r*cos(angle),2.14*g,1.28+r*sin(angle))
        for j in range(8):
            m.face("plain",[eye,iris(j,.45),iris(j+1,.45)][::-g],colour("081311"))
            m.face("metal",[iris(j,.45),iris(j+1,.45),iris(j+1,.7),iris(j,.7)][::g],
                   colour("a4863a" if smoked else "c7b466"))


def line(m,x,z,count,spacing,smoked=True):
    """Detachable hooks. Their wood rail and S hooks stay put when the catch sells."""
    for k in range(count):
        y=(k-(count-1)/2.)*spacing
        size=m.rng.uniform(.76,1.073)
        with m.frame((x,y,z-.087),m.rng.uniform(-21.,21.)):
            bream(m,(0.,0.,-.113*size),size,smoked)


def irons(m,x,z,count,spacing):
    for k in range(count):
        y=(k-(count-1)/2.)*spacing
        cord(m,[(x+dx,y,z+h) for dx,h in ((.023,.007),(.013,.029),(-.012,.03),
                (-.024,.012),(-.024,-.027),(.021,-.08),(.011,-.095),
                (-.012,-.094),(-.021,-.073))],.0037,IRON,sides=5,mat="metal")


def pot(m,x,y,z,s=1.,red=False):
    """Hazel fish pot with tapered funnel. The X axis is the long axis."""
    rings=((- .62,.133),(-.552,.22),(-.34,.265),(.04,.278),(.36,.249),(.481,.209),
           (.556,.176),(.536,.153),(.283,.091),(.185,.071))
    def point(a,r,t):
        return x+s*a,y+s*r*cos(t),z+s*(.278+r*sin(t))
    for j,(a,r) in enumerate(rings):
        strap=red and j in (1,5)
        for k in (-1,1) if j in (1,3,5) else (0,):
            cord(m,[point(a+k*.009,r+.005,i*tau/22) for i in range(22)],
                 s*(.009 if j<7 else .0067),RED if strap else m.varied(TWINE),
                 reference=X,loop=True,sides=5,mat="cloth")
    for i in range(28):
        t=tau*i/28
        route=[point(a,r,t+.07*a) for a,r in rings]
        cord(m,route,s*.0076,m.varied(OAK,.24),sides=4,reference=Z,mat="wood")
    for i in range(7):
        a,b=point(*rings[0],tau*i/14.),point(*rings[0],tau*i/14.+tau/2)
        m.rod(a,b,.0067*s,DRIFT,n=4)
    for sign in (-1,1):
        route=[point(-.34,.276,tau*.25+sign*.53),point(-.29,.35,tau*.25+sign*.34),
               point(-.18,.387,tau*.25),point(-.105,.369,tau*.25),
               point(.04,.287,tau*.25+sign*.42)]
        cord(m,route,.009*s,TWINE,reference=Y,sides=5)


def coil(m,x,y,z,radius,turns=5):
    path=[]
    for i in range(turns*25+1):
        a=i*tau/25
        r=radius*(.37+.63*i/(turns*25))
        path.append((x+r*cos(a),y+r*.83*sin(a),z+.0127+.002*sin(2*a)))
    cord(m,path,.0114,TWINE,reference=Z,sides=6)


def seine(m,x,y,z,half=1.69,height=1.81):
    """A seine hung to mend, with discernible hand-lashed floats and leads."""
    knots,rows=22,12
    def at(a,b):
        u,v=a/knots,b/rows
        t=sin(u*tau*.5)
        return (x+(.12*sin(u*tau*2.7+.61*v)+.031*sin(v*tau))*t,
                y+half*(2*u-1.)+.031*t*sin(6.71*v),
                z+v*height-t*(.153+.094*(1-v)))
    for k in (0,rows):
        cord(m,[at(i,k) for i in range(knots+1)],.014,TAR if k==0 else TWINE,reference=Z)
        for i in range(1,knots,2):
            a=at(i,k)
            if k:
                m.rod(add(a,(0.,-.059,0.)),add(a,(0.,.061,0.)),.050,
                      m.varied(OAK if i%3 else RED),"wood" if i%3 else "plain",9,r2=.041)
            else:
                m.rod(a,add(a,(0.,0.,-.057)),.031,IRON,"metal",7,r2=.038)
    for d in (-1,1):
        for start in range(-rows,knots+rows+1,2):
            route=[at(start+j*d,j) for j in range(rows+1) if 0<=start+j*d<=knots]
            if len(route)>=3:
                cord(m,route,.0043,m.varied(TWINE if d<0 else TAR,.25),reference=X,sides=4)
    for edge in (0,knots):
        cord(m,[at(edge,j) for j in range(rows+1)],.013,TWINE,reference=X)
