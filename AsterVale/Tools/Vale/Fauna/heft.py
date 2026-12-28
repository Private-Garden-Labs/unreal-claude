"""A small hill ewe. One skeleton supports flecked grey adults and dark lambs.

The proportions are of the rounded, short-legged northern hill breeds.
Coordinates are centimetres. The body, neck, jaws, poll and legs each have
their own profile. The fixed, component-space leg landmarks also define the
reference pose for the contact solver in ValeFlock.cpp.
"""
from random import Random
from math import sin,cos,tau,pi,exp
from .skin import Skin,Rig,add,sub,mul,dot,cross,mix,tint,colour,unit,X,Y,Z
from landform import ramp

FACE = colour("e0d9c7")
CHEEK = colour("b8ad99")
WOOL = colour("848487")
RUMP = colour("747171")
SHADOW = colour("53493f")
SOCK = colour("e0d4c0")
SEAM = colour("392d28")
HORN = colour("817265")
HIDE = colour("382e2b")
IRIS = colour("634830")
INK = colour("211b1e")
# Alpha distinguishes fine white hair, wool and bare skin in the material.
FUR, SHORT, TENDER, BARE, WET = 1.,.61,.39,.2,.04
LEGS={
    "fore":((25.,10.4,51.),(17.2,10.4,34.2),(25.,10.4,17.8),(24.3,10.4,6.1),(26.,10.4,3.8)),
    "hind":((-26.,10.5,52.),(-15.3,10.5,35.8),(-29.,10.5,19.5),(-28.,10.5,5.9),(-26.5,10.5,3.8))
}


def local(p,side):
    return p[0],p[1]*side,p[2]


def sides():
    return ((1,"r"),(-1,"l"))


def skeleton():
    rig=Rig()
    rig.bone("back","root",(0.,0.,49.))
    rig.bone("brisket","back",(15.,0.,48.))
    rig.bone("croup","back",(-17.,0.,48.))
    rig.bone("nape","brisket",(25.,0.,48.5))
    rig.bone("throat","nape",(41.5,0.,62.))
    rig.bone("skull","throat",(56.2,0.,70.3))
    rig.bone("jaw","skull",(58.1,0.,66.3))
    rig.bone("dock","croup",(-36.5,0.,61.))
    for sign,key in sides():
        rig.bone("ear_"+key,"skull",local((56.8,5.9,74.),sign))
        rig.bone("lid_"+key,"skull",local((63.993,7.86,70.29),sign))
        for name,path in LEGS.items():
            parent="brisket" if name=="fore" else "croup"
            for j,p in enumerate(path):
                label=name+str(j)+"_"+key
                rig.bone(label,parent,local(p,sign))
                parent=label
    return rig


def flecks(p):
    x,y,z=p
    return .39*sin(.55*x+.63*y-.15*z)+.27*cos(.45*z-.48*x-.64*y)+.19*sin(1.34*x+.67*y+1.54*z)+.15*sin(2.42*x+y-.39*z)


def hair(size,phase):
    def locks(i,j,t,a,b):
        u=i*phase
        r=(.49*sin(11*t+u*1.14)*cos(3.*t-u*1.67)+.37*cos(t*17.+u*.6)
           +.44*sin(23.*t-1.6*u)*sin(u*2.7+t*.7)+.33*cos(t*6.+u*.75))
        d=size*r/max(3.,(a*a+b*b)**.5)
        return a*(1.+d),b*(1.+d),.36*size*sin(t*9.-u*.84)
    return locks


def locks(s,rows,seed,rate,heft):
    """Short overhanging locks, rooted inside the smooth underlying coat.

    Every strand inherits the skin weights of its own anchor so an extended
    neck does not leave loose hair behind. Taper along gravity on the flanks.
    """
    if s.lod==2:
        return
    rng=Random(seed)
    for i,ring in enumerate(rows[1:-1]):
        for j,k in enumerate(ring[:-1]):
            if rng.random()>=rate*(.24 if s.lod else 1.):
                continue
            p,n=s.points[k],s.normals[k]
            if n[0]>.76 or p[2]<23.5:
                continue
            mask=ramp(31.,47.,p[2])*ramp(68.,61.,p[0])
            axis=(-.34+.48*flecks(p)+.33*sin(i*1.67+j*3.47),rng.uniform(-.44,.44),-.96)
            steer=sub(axis,mul(n,dot(n,axis)))
            if dot(steer,steer)<.004:
                continue
            down=unit(steer)
            across=unit(cross(n,down))
            d=rng.uniform(1.07,2.4)*heft*(.8+.41*mask)
            w=rng.uniform(.28,.77)*heft
            h=rng.uniform(.18,.73)*heft
            col=s.colours[k][:3]
            uv=s.uv[k]
            influence=[(b,v) for b,v in zip(s.ids[k],s.weights[k]) if v>.00001]
            keys=list(s.rig.bones.keys())
            ids=[(keys[b],v) for b,v in influence]
            variation=rng.uniform(.92,1.11)
            # Bend the tips across the nap. Their ends turn back into the
            # underlying fleece so the glancing light breaks up into curls.
            verts=[]
            turn=rng.uniform(-.88,.88)
            for a,b,z,shade in ((-1.,-.43,-.55,.99),(0.,-.46,-.41,1.03),(1.,-.43,-.55,1.),
                                (-.92-.18*turn,.35,h*.28,.98),(-.28*turn,.45,h,1.08),
                                (.81-.18*turn,.38,h*.36,1.),(turn,.91,-.054*h,1.023)):
                point=add(p,add(mul(across,a*w),add(mul(n,z),mul(down,b*d))))
                normal=unit(add(n,add(mul(across,.31*a),mul(down,.21*b))))
                texture=(uv[0]+a*w*.072,uv[1]+b*d*.046)
                verts.append(s.vertex(point,normal,texture,(*tint(col,shade*variation),FUR),ids))
            for a,b,c in ((0,1,3),(3,1,4),(1,2,4),(4,2,5),(3,4,6),(4,5,6)):
                s.faces.append((verts[a],verts[b],verts[c]))


def body(s):
    rows=[(-41.8,51,2.7,3.3),(-40.3,51.2,8.5,10.9),(-36.9,50.2,13.2,16.9),
          (-32.4,50.8,16.,19.2),(-27.,51.1,17.1,20.5),(-20.,50.2,17.2,21.5),
          (-12.,49.4,18.1,21.75),(-4.,48.5,19.4,22.26),(3.,48.1,19.7,22.5),
          (10.,48.4,19.2,22.6),(17.3,49.2,18.34,22.5),(24.5,50.,17.65,22.44),
          (29.9,51.2,16.1,21.2),(34.5,51.1,13.57,18.9),(38.,51.6,10.1,15.2),
          (40.8,51.7,6.2,10.9),(42.5,52.,2.8,5.7)]
    if s.lod==0:
        rows=[p for a,b in zip(rows,rows[1:]) for p in (a,mix(a,b,.33),mix(a,b,.67))]+[rows[-1]]
    elif s.lod==2:
        rows=rows[::2]
    def shade(i,j,p,n):
        x,y,z=p
        mottling=flecks(p)
        c=mix(RUMP,WOOL,ramp(22.,57.,z+.26*y))
        c=mix(c,CHEEK,.29*ramp(18.,37.,x))
        k=.63+.45*ramp(31.,63.,z)+mottling*.31+.12*sin(x*.172+z*.237+sin(.39*x))
        return (*tint(c,k),FUR)
    def binding(i,j,p):
        end=ramp(3.,28.,abs(p[0]))
        return [("croup" if p[0]<0 else "brisket",end),("back",1.-end)]
    fleece=s.tube([(x,0.,z) for x,z,w,h in rows],[(w,h) for x,z,w,h in rows],
           (54,25,11)[s.lod],binding,shade,across=Y,fixed=X,phase=.27,
           sculpt=hair((1.17,.82,.4)[s.lod],(.77,1.56,2.1)[s.lod]))
    locks(s,fleece,4321,.51,1.12)
    tail=[(-36.5,0.,61.),(-41.,0.,59.8),(-43.,0.,55.),(-43.8,0.,48.),
          (-44.4,0.,41.3),(-45.5,0.,37.5),(-45.4,0.,36.3)]
    s.tube(tail,[(3.7,3.9),(4.2,4.7),(4.6,4.4),(4.,3.2),(3.1,2.9),(2.,1.8),(.96,.75)],
           (14,9,5)[s.lod],"dock",(*RUMP,FUR),sculpt=hair(.32,.85))


def neck(s):
    path=[(19.,0.,42.),(27.,0.,50.),(32.,0.,54.7),(37.6,0.,58.7),(41.5,0.,62.),
          (45.5,0.,64.6),(49.6,0.,67.7),(53.4,0.,69.1),(57.1,0.,70.2),(60.,0.,70.)]
    radii=[(14.,14.5),(16.,17.),(15.7,17.7),(14.6,16.7),(13.9,15.5),
           (13.5,14.4),(12.3,13.2),(10.8,12.4),(9.36,10.13),(7.,7.14)]
    binds=[("brisket",1.),("brisket",.51),("brisket",.25),("throat",.24),("throat",.54),
           ("throat",.87),("skull",.12),("skull",.32),("skull",.75),("skull",1.)]
    def weights(i,j,p):
        key,k=binds[i]
        other="throat" if key=="skull" else "nape"
        return [(key,k),(other,1.-k)]
    def shade(i,j,p,n):
        c=mix(WOOL,CHEEK,ramp(1,9,i))
        return (*tint(c,1.+.14*flecks(p)+.1*n[2]),FUR)
    mane=s.tube(path,radii,(41,20,9)[s.lod],weights,shade,sculpt=hair(.89,1.18))
    locks(s,mane,6517,.7,1.3)


def head(s):
    # A broad poll and full forehead narrow below the temples into a bony
    # bridge. The nose leather occupies only the lip of an otherwise pale face.
    outline=[(51.,70.4,3.3,4.),(54.,70.7,7.1,7.8),(56.4,70.45,8.52,9.43),
             (58.8,69.9,9.48,10.48),(60.7,69.42,9.61,10.87),(62.2,69.22,9.21,10.51),
             (63.8,68.94,8.49,10.07),(65.2,68.31,7.97,9.55),(66.81,66.97,7.02,8.41),
             (68.1,65.44,6.12,7.69),(69.44,64.12,5.75,7.),(70.91,62.76,5.49,6.47),
             (72.33,61.61,5.25,5.91),(73.34,60.74,5.09,5.32),(74.45,60.12,4.76,4.62),
             (75.32,59.72,4.09,3.75),(76.01,59.42,2.93,2.79),(76.42,59.38,1.58,1.09)]
    if s.lod==2:
        outline=outline[::2]+[outline[-1]]
    def paint(i,j,p,n):
        x,y,z=p
        pit=exp(-((x-64.3)**2/5.45+(z-70.1)**2/3.3))
        trough=exp(-((x-66.5)**2/3.4+(z-68.12)**2/4.2))
        muzzle=ramp(71.37,76.,x+.45*flecks(p))
        rim=ramp(.1,.95,abs(n[1]))
        mask=(.81*pit+.48*trough)*rim
        c=mix(FACE,CHEEK,.64*muzzle+.19*ramp(64.,60.,z))
        c=mix(c,colour("68584c"),mask)
        return (*tint(c,.87+.11*n[2]+.096*flecks(p)+.086*rim),SHORT)
    def cheeks(i,j,t,a,b):
        x,z,w,h=outline[i]
        hollow=exp(-((x-64.04)**2/3.1+(z+b-70.12)**2/3.84))
        brow=exp(-((x-63.7)**2/8.+(z+b-72.51)**2/2.81))
        y=a*(1.-.132*hollow+.078*brow)+.061*sin(t*9.-i*.83)
        cleft=exp(-(a*a)/.86)*ramp(73.,76.,x)*ramp(61.,58.,z+b)
        return y,b+.083*cos(t*11.+i*.72),-.44*cleft
    s.tube([(x,0.,z) for x,z,w,h in outline],[(w,h) for x,z,w,h in outline],
           (44,20,10)[s.lod],"skull",paint,fixed=X,sculpt=cheeks,repeat=14.1)
    mandible=[(56.,0.,66.4),(59.2,0.,63.5),(62.4,0.,60.82),(65.3,0.,58.99),
              (68.1,0.,57.12),(70.62,0.,55.87),(72.19,0.,55.03),(73.39,0.,54.71),
              (74.52,0.,54.66),(75.09,0.,54.92)]
    def chin(i,j,p,n):
        c=mix(CHEEK,FACE,ramp(3,8,i)*.81)
        return (*tint(c,.92+.09*flecks(p)),SHORT)
    s.tube(mandible,[(4.8,3.2),(7.2,4.8),(7.16,4.02),(5.7,3.83),(4.51,3.01),
               (4.11,2.51),(3.86,2.11),(3.44,1.97),(2.65,1.49),(1.54,.8)],
               (22,12,6)[s.lod],"jaw",chin,repeat=13.7)
    for sign,key in sides():
        def hem(path,widths,bind,c,across=Z,sides=6):
            s.tube([local(p,sign) for p in path],widths,sides,bind,c,across=across)
        # Each nostril opens laterally. The alae run into a short cleft at
        # the centre of the paired lips. Their rough outer edge stays pale.
        nose=local((75.52,2.35,59.01),sign)
        az=unit(local((.747,.605,-.271),sign))
        v=unit(local((-.595,.788,.573),sign))
        s.ellipse(nose,(.99,2.31,1.21),"skull",(*colour("665249"),TENDER),
                  (14,10,5)[s.lod],(6,4,3)[s.lod],az,v)
        s.ellipse(add(nose,mul(az,.70)),(.47,1.87,.677),"skull",(*INK,BARE),
                  (12,9,5)[s.lod],(5,4,3)[s.lod],az,v)
        s.ellipse(local((75.48,1.52,56.94),sign),(1.02,1.81,1.32),"skull",
                  (*colour("958170"),SHORT),(12,9,5)[s.lod],(6,4,3)[s.lod],unit((.95,0.,-.31)))
        if s.lod<2:
            hem([(73.99,4.28,59.35),(74.72,4.146,60.58),(75.61,3.42,60.88),
                 (76.39,2.309,60.31),(76.76,1.03,59.47),(76.61,.14,59.12)],
                [(.19,.16),(.25,.21),(.31,.28),(.286,.221),(.233,.214),(.104,.12)],
                "skull",(*CHEEK,SHORT))
            hem([(69.01,4.1,58.),(70.81,3.89,56.79),(72.14,3.36,55.88),
                 (73.26,3.21,55.35),(74.18,2.93,55.18),(74.98,2.12,55.23),
                 (75.39,1.38,55.44),(75.64,.41,55.74),(75.71,0.,55.89)],
                [(.045,.044),(.082,.079),(.102,.071),(.118,.1),(.163,.151),
                 (.17,.143),(.172,.159),(.161,.143),(.123,.107)],
                "skull",(*SEAM,BARE))
        if not s.lod:
            for n in range(7):
                x,y,z=73.12+.392*n,4.72-n*.33,57.56+.373*sin(n*16.72)
                hem([(x,y-.45,z),(x+.28,y+.17,z-.11),(x+.75,y+.59,z-.87)],
                    [(.042,.039),(.04,.04),(.008,.009)],"skull",(*SOCK,SHORT),sides=3)
        eye=local((63.993,7.76,70.29),sign)
        az=unit(local((.294,.948,.095),sign))
        transverse=unit(cross(Z,az))
        if sign>0:
            transverse=mul(transverse,-1.)
        n=(17,10,6)[s.lod]
        s.ellipse(eye,(.99,1.72,1.196),"skull",(*SEAM,BARE),n,(8,5,3)[s.lod],az,transverse)
        if s.lod<2:
            s.ellipse(add(eye,mul(az,.48)),(.63,1.26,.884),"skull",(*IRIS,WET),n,6,az,transverse)
            s.ellipse(add(eye,mul(az,1.048)),(.11,.923,.354),"skull",(*INK,WET),n,4,az,transverse)
            # Raised upper and lower eyelids intersect the hair around the
            # orbit. A darker corner continues down the preorbital groove.
            for which in (-1,1):
                arc=[]
                widths=[]
                for i in range(11):
                    u=i*pi/10
                    dist=1.84*cos(u)
                    far=.91-.85*abs(cos(u))**1.4
                    h=which*(.76+.18*which)*sin(u)-dist*.183
                    arc.append(add(add(eye,mul(az,far)),add(mul(transverse,dist),mul(Z,h))))
                    widths.append((.224+.124*abs(cos(u)),.215+.096*which))
                s.tube(arc,widths,7,"lid_"+key if which==1 else "skull",
                       (*(colour("9c8977") if which==1 else CHEEK),SHORT),across=az)
            hem([(64.72,8.03,69.8),(65.61,7.64,69.55),(66.25,7.17,68.64),(66.57,6.72,68.13)],
                [(.191,.18),(.139,.103),(.103,.087),(.056,.035)],
                "skull",(*colour("85756a"),SHORT))
            if not s.lod:
                # A line of lashes with individual outward curvature.
                for j in range(8):
                    i=j+1
                    h=(i-4.5)/4.5
                    p=add(arc[i],mul(az,.24))
                    d=add(mul(az,.43+.07*cos(i*27.3)),mul(transverse,-.25*h))
                    s.tube([p,add(p,d),add(add(p,mul(d,1.53)),mul(Z,.25))],
                           [(.058,.048),(.043,.047),(.007,.009)],3,"lid_"+key,(*HIDE,SHORT),across=Z)
        # Thin, folded auricle. The front is concave, with a furred rim and
        # a ridge from the attachment running into the hollow of the ear.
        ear=[local(p,sign) for p in [(57.,5.9,74.),(56.7,9.,74.8),(55.57,12.35,75.44),
             (54.9,15.9,75.5),(54.6,18.78,75.61),(54.8,20.56,75.96),(55.1,21.65,76.1)]]
        def shade(i,j,p,normal):
            rose=ramp(.0,.691,normal[0])*ramp(.8,2.9,i)*ramp(6.6,4.,i)*ramp(2.42,1.33,abs(p[2]-75.6))
            return (*tint(mix(FACE,colour("996d5e"),rose),.74+.12*flecks(p)),SHORT-.097*rose)
        def cup(i,j,t,a,b):
            curl=ramp(0,3,i)*ramp(6,4,i)
            return a,b+sign*curl*(.288*a*a-1.11+.171*sin(t*5.+i*.33)),.18*curl*sin(3.*t)
        s.tube(ear,[(1.94,1.43),(2.24,1.061),(2.72,.79),(2.89,.57),(2.12,.397),
                    (1.34,.32),(.39,.118)],(20,12,6)[s.lod],"ear_"+key,shade,across=Z,sculpt=cup,repeat=11.4)
    if s.lod<2:
        s.tube([(76.22,0.,55.98),(76.21,0.,56.84),(76.32,0.,58.79),(76.47,0.,59.11)],
               [(.05,.07),(.086,.075),(.102,.084),(.033,.021)],5,"skull",(*SEAM,TENDER))


def legs(s):
    for sign,key in sides():
        for name,path in LEGS.items():
            f=name=="fore"
            def bone(k):
                return name+str(k)+"_"+key
            # The ulna lies within the chest silhouette. Below the elbow
            # the canon narrows and the two toes have independent soles.
            a,b,c,d,e=[local(q,sign) for q in path]
            joints=[add(a,(0.,0.,5.4)),a,mix(a,b,.38),mix(a,b,.76),b,
                    mix(b,c,.25),mix(b,c,.65),c,mix(c,d,.18),mix(c,d,.66),d,e]
            radii=[(6.6,7.2),(8.2,9.3),(8.47,8.98),(7.7,8.67),(7.34,6.45),
                   (5.8,5.7),(3.3,3.54),(2.76,3.53),(2.06,2.4),(1.72,1.97),
                   (2.03,2.86),(2.01,2.5)]
            if not f:
                # The haunch carries considerably more mass than the forearm.
                radii[:6]=[(8.,10.5),(9.1,11.3),(9.,12.5),(7.72,10.8),(6.85,9.3),(5.15,7.03)]
                radii[7]=(2.92,4.12)
            # Bury the upper leg inside the coat, then match the coat
            # colour before the pale stockings begin.
            for j,reduction in enumerate((.59,.66,.82,.86,.92,.99)):
                radii[j]=tuple(a*reduction for a in radii[j])
            def joints_at(i,j,p):
                value=(0,0,.053,.17,.48,.9,1.12,1.56,1.91,2.08,2.51,3.42)[i]
                n=int(value)
                return [(bone(n),1.-(value-n)),(bone(n+1),value-n)]
            def fibre(i,j,p,n):
                blend=ramp(5.1,7.4,i+.52*flecks(p))
                col=mix(mix(WOOL,RUMP,ramp(0.,4.,i)),SOCK,blend)
                pigment=1.-.31*ramp(9.,11.,i)+.072*flecks(p)
                return (*tint(col,pigment),FUR-blend*(FUR-SHORT))
            s.tube(joints,radii,(18,10,6)[s.lod],joints_at,fibre,
                   sculpt=hair(.32,.54))
            def pair(q):
                x,y,z=q
                return local((x+e[0],y+abs(e[1]),z),sign)
            for toe in (1,-1):
                pied=[pair(q) for q in [(-.64,.73*toe,4.72),(-.32,.82*toe,3.66),
                        (.14,1.11*toe,2.51),(.46,1.29*toe,.58),(.61,1.27*toe,.03)]]
                s.tube(pied,[(1.11,1.98),(1.47,2.62),(1.25,3.24),(1.14,3.58),(1.,3.33)],
                       (11,7,5)[s.lod],bone(4),(*HORN,BARE),fixed=(0.,0.,-1.))
                if not s.lod:
                    s.ellipse(pair((-2.32,1.41*toe,5.88)),(.55,.73,1.05),bone(3),(*SEAM,BARE),7,4)


def design(lod):
    s=Skin(skeleton(),lod)
    body(s)
    neck(s)
    head(s)
    legs(s)
    return s
