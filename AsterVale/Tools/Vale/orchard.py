"""Waterlogged fruit trees, chipped flagstones and sorted silt.

Pollarding leaves a hollow knuckle above the original stem. All child
branches begin on the parent centre line, including the snapped spurs.
"""
from math import cos,sin,pi,tau
from Hamlet.joinery import (add, mul, mix, colour, tint, cross, unit,
                            ASH, MOSS, DRIFT, OAK, STONE, Z)
from organic import branch
from landform import Noise, ramp

STAIN=(.46,.48,.32)
BARK=(.52,.46,.39)
SNAP=(.73,.63,.49)


def limb(m,root,azimuth,span,rise,thick,level,beard):
    rng=m.rng
    n=(8,7,5,4)[level]
    pts=[root]
    wave=rng.uniform(-.45,.47)
    levels=(8,6,5,3)[level]
    chipped=level>=3 or (level>=1 and rng.random()<.19)
    taper=rng.uniform(.39,.61) if level<3 else .22
    radii=[thick*1.14]
    for j in range(levels):
        v=(j+1)/levels
        a=azimuth+wave*sin(4.1*v)+rng.uniform(-.18,.18)
        length=span*(1.31-.69*v)/levels
        up=(rise*(.73+.54*v)+.22*span*cos(v*5.2+.65))/levels
        pts.append(add(pts[-1],(length*cos(a),length*sin(a),up)))
        radii.append(thick*(1.-v*(1.-taper))*(1.+.11*sin(13.*v)))
    branch(m,"wood",pts,radii,n,m.varied(BARK,.22),SNAP,rng.uniform(0.,tau),1.36 if chipped else .62,.175)
    if beard and level<=1:
        # Weathered narrow strips hang below the slow side of the main limbs.
        mid=pts[len(pts)//2]
        for j in range(rng.randint(3,8)):
            p=(mid[0]+rng.uniform(-.05,.05),mid[1]+rng.uniform(-.05,.05),mid[2]+.01)
            dz=rng.uniform(.14,.43)
            path=[p,add(p,(.016,-.025,-.09)),add(p,(.04,-.061,-dz))]
            branch(m,"wood",path,[.011,.008,.0018],4,STAIN,STAIN,rng.random(),.04,.26)
    if chipped:
        return
    sign=rng.choice((-1,1))
    # Secondary side shoots leave a bark collar. Some remain under the forks.
    for j in range(3 if level==0 else 2):
        i=(levels,levels-2,rng.randint(2,4))[j]
        turn=sign*(rng.uniform(.24,.56) if j==0 else rng.uniform(.86,1.42))
        ratio=rng.uniform(.54,.87) if j<2 else rng.uniform(.24,.48)
        length=(span*.7+rise*.31)*ratio
        height=rise*rng.uniform(.16,.91) if j!=2 else -.017
        limb(m,pts[i],azimuth+turn,length,height,min(.86*radii[i],thick*.45),level+1,beard and j==0)
        sign=-sign


def bole(kit,k):
    m=kit.mesh("Perry_Bole"+str(k),collision=False)
    rng=m.rng
    dx,dy=rng.uniform(-.31,.38),rng.uniform(-.23,.33)
    twist,scale=rng.random()*tau,rng.uniform(1.21,1.67)
    outer=[.44,.35,.30,.253,.227,.221,.209,.191,.183,.199,.219,.24,.209,.15]
    pts=[]
    for j,r in enumerate(outer):
        v=j/(len(outer)-1)
        pts.append((v*dx+.086*sin(twist+v*5.9),v*dy+.078*sin(6.6*v),-.39+(scale+.39)*v))
    branch(m,"wood",pts,outer,17,BARK,SNAP,twist,1.03,.22)
    for j in range(9):
        a=tau*(j+.41*rng.random())/9
        length=rng.uniform(.45,1.32)
        path=[pts[4]]
        for k1 in range(1,6):
            v=.2*k1
            q=a+.25*sin(5.*v+j)
            path.append((pts[3][0]+length*v*cos(q),pts[3][1]+length*v*sin(q),
                         .36*(1.-v)**2-.22*v-.06))
        branch(m,"wood",path,[.169,.126,.098,.061,.041,.018],7,STAIN,BARK,a)
    for j in range(4+k%2):
        a=tau*(j+.30*rng.random())/(4+k%2)+twist
        limb(m,pts[rng.choice((10,11,12))],a,rng.uniform(.6,1.19),
             rng.uniform(.59,1.25),rng.uniform(.118,.152),0,j%2==0)


def flags(m):
    """The central path is kept clear. Mud collects against the lost walls."""
    from random import Random
    rng=Random(8924)
    m.box("rock",0,0,.009,9.3,6.43,.032,(.37,.35,.298),.014)
    with m.detail(55127):
        for j in range(13):
            y=(j-6)*.49
            x=-4.53
            w=rng.uniform(.31,.67)
            while x<4.46:
                if x+w>4.18:
                    w=4.52-x
                op=m.varied(rng.choice((DRIFT,MOSS,STONE,ASH,DRIFT,DRIFT)),.24)
                broken=rng.random()<.067
                if not broken:
                    m.box("gneiss",x+w*.5,y,.027,w-.011,.476+rng.uniform(-.014,.007),
                          .063+rng.uniform(-.012,.025),op,.026)
                else:
                    for side in (-1,1):
                        a=x+w*.5+.231*w*side
                        b=y+rng.uniform(-.024,.024)
                        with m.frame((a,b,.012),rng.uniform(-6.,7.)):
                            m.box("rock",0.,0.,.014,.40*w,.416,.073,op,.022)
                x+=w
                w=rng.uniform(.43,.88)
        for j in range(16):
            # Rounded aprons of gravel and leaf litter. All bottoms are
            # bedded in the flags, including across broken joints.
            angle=rng.uniform(0.,tau)
            x=rng.choice((-1.,1.))*rng.uniform(1.8,4.35)
            y=rng.choice((-1.,1.))*rng.uniform(2.42,3.10)
            r=rng.uniform(.19,.62)
            m.turned(x,y,0.,[(.01,r),(.063,r*.87),(.105,r*.67),(.156,r*.31),(.16,.047)],
                     m.varied(STAIN,.23),"rock",13)
            for i in range(24):
                a=angle+i*tau/24
                span=r*rng.uniform(.33,1.57)
                scale=rng.uniform(.018,.096)
                with m.frame((x+span*cos(a),y+span*sin(a),.045),rng.uniform(-180.,180.)):
                    m.box("rock",0.,0.,0.,1.63*scale,scale,1.38*scale,m.varied(MOSS,.48),scale*.36)


def patina(kit):
    """Bake patchy mineral staining at the joints into existing vertex colour."""
    patches=Noise(281)
    fine=Noise(816)
    for name,m in kit.meshes.items():
        for key,s in m.sections.items():
            if key=="metal":
                continue
            for i,((x,y,z),n,base) in enumerate(zip(s.positions,s.normals,s.colours)):
                cover=patches(.6*x+.47*y-.21*z,.61*z-.27*y)
                mark=fine(4.6*x+2.7*y-.32*z,2.1*y+4.*z)
                tinting=ramp(-.59,1.1,cover+mark*.31+.55*ramp(1.38,.05,z))
                # More sediment on horizontal surfaces. Suppress white cut stone.
                fade=1.-.24*ramp(.69,.993,n[2])-.27*tinting
                green=mix((1.,1.,1.),(.64,.94,.46),tinting)
                s.colours[i]=tuple(min(.99,b*c*fade) for b,c in zip(base,green))
