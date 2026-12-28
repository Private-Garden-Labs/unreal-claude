"""An original common swift in its extended gliding pose.

Centimetres, nose +X. The wing has an elliptical leading edge, a shallow
camber and a fan of overlapping primaries. Both wrists can sweep back
without disconnecting the inner remiges. Primary shafts follow the arc of
the hand. Tail fans spread independently around the pygostyle.
"""
from math import cos,sin,pi,sqrt
from .skin import Skin,Rig,add,sub,mul,cross,mix,tint,colour,unit,X,Y,Z
from landform import ramp


MANTLE=colour("413d39")
CHEST=colour("524b47")
HEAD=colour("433d37")
CHEEK=colour("382f2a")
CHIN=colour("cec5af")
BASE=colour("453e3a")
TEAL=colour("333435")
VANE=colour("47423d")
SHAFT=colour("72675a")
INK=colour("140f0f")
PEAK=colour("282325")
WHITE=colour("9b9079")
SIDES=((1,"r"),(-1,"l"))
# Feather intensity and wet-surface roughness are stored as a single mask.
SHEATH,PLUME,SKIN,GLASS,COVERT=.86,.68,.39,.04,.98


def skeleton():
    rig=Rig()
    rig.bone("keel","root",(0.,0.,0.))
    rig.bone("head","keel",(3.15,0.,.59))
    for side,k in SIDES:
        rig.bone("arm_"+k,"keel",(1.04,side*1.,.51))
        rig.bone("wrist_"+k,"arm_"+k,(1.57,side*7.26,.52))
        rig.bone("prim_"+k,"wrist_"+k,(1.11,side*12.69,.49))
        rig.bone("fork_"+k,"keel",(-4.2,side*.37,.21))
    return rig


def body(s):
    lod=s.lod
    seq=[(-5.84,.32,.49,.21),(-5.11,.29,.88,.4),(-4.27,.20,1.14,.73),
         (-2.72,.1,1.4,1.19),(-1.,-.13,1.673,1.49),(.66,-.16,1.791,1.624),
         (1.83,-.102,1.79,1.562),(2.77,.117,1.51,1.349),
         (3.61,.427,1.343,1.208),(4.31,.57,1.34,1.15),(4.93,.55,1.16,.94),
         (5.41,.48,.83,.66),(5.64,.42,.49,.33),(5.71,.32,.17,.12)]
    if lod==2:
        seq=[seq[i] for i in [0,2,4,6,8,10,12]]
    def shade(i,j,p,n):
        mantle=mix(CHEST,MANTLE,ramp(-.4,.4,n[2]))
        front=mix(CHEEK,HEAD,ramp(-.1,.42,n[2]))
        pale=ramp(2.78,4.14,p[0])*ramp(-.56,-.92,n[2])*ramp(1.05,.62,abs(p[1]))
        mask=ramp(4.23,4.94,p[0])*ramp(.3,.82,abs(n[1]))*ramp(.6,.11,abs(p[2]-.82))
        base=mix(mix(mantle,front,ramp(2.47,3.55,p[0])),CHIN,pale)
        edge=1.+.081*sin(p[0]*12.+p[2]*2.05)-.119*ramp(.54,.04,abs(n[2]))
        cloud=ramp(-1.83,-4.732,p[0])*ramp(.82,.31,abs(p[1]))
        return (*tint(mix(base,INK,mask),edge+.146*cloud),PLUME)
    def binding(i,j,p):
        w=ramp(2.03,4.12,p[0])
        return (("keel",1.-w),("head",w))
    s.tube([(x,0.,z) for x,z,w,h in seq],[(w,h) for x,z,w,h in seq],
           (18,11,6)[lod],binding,shade,repeat=2.65,fixed=X)
    beak=[(5.15,.42,.74,.18),(5.74,.34,.47,.15),(6.16,.31,.23,.112),(6.46,.17,.067,.039)]
    if lod==2:
        beak=[beak[i] for i in (0,3)]
    s.tube([(x,0.,z) for x,z,w,h in beak],[(w,h) for x,z,w,h in beak],
           (10,6,4)[lod],"head",(*PEAK,SKIN),fixed=X)
    if lod==2:
        return
    for side,key in SIDES:
        p=(4.89,1.072*side,.792)
        v=unit((.48,.88*side,.19))
        if not lod:
            s.ellipse(p,(.142,.268,.258),"head",(*BASE,SKIN),12,5,axis=v,across=Z)
        s.ellipse(add(p,mul(v,.05)),(.148,.213,.209),"head",(*INK,GLASS),
                  11 if not lod else 6,5 if not lod else 3,axis=v,across=Z)
        if not lod:
            # Raised upper eyelid, then the gape line behind the short bill.
            s.tube([(4.62,1.197*side,.85),(4.78,1.153*side,1.046),
                    (4.997,1.065*side,1.024),(5.126,.95*side,.848)],
                   [(.061,.036),(.044,.045),(.049,.031),(.021,.017)],6,
                   "head",(*HEAD,SKIN),across=Z)
            s.tube([(4.71,1.262*side,.321),(5.12,1.063*side,.266),
                    (5.61,.556*side,.258),(6.23,.181*side,.209)],
                   [(.019,.011),(.034,.031),(.048,.026),(.024,.012)],5,
                   "head",(*INK,SKIN),across=Z)


def wing_weights(k):
    def bind(i,j,p):
        y=abs(p[1])
        a=ramp(.36,2.44,y)
        b=ramp(4.7,9.23,y)
        c=ramp(10.43,14.7,y)
        return (("keel",1.-a),("arm_"+k,a-b),("wrist_"+k,b-c),("prim_"+k,c))
    return bind


def feather(s,bind,root,apex,side,w,tone,bow=0.,secondary=False):
    """Thin asymmetric vanes. The longest flight feathers have a raised rachis."""
    lod=s.lod
    if lod==0:
        ts=(.0,.41,.78,.935,1.)
        width=(.44,1.,.81,.49,.062)
    else:
        ts=(0.,.69,1.)
        width=(.56,1.,.081)
    axis=unit(sub(apex,root))
    across=unit(cross(axis,Z))
    path=[]
    for t in ts:
        p=mix(root,apex,t)
        path.append(add(add(p,mul(across,bow*sin(t*pi))),mul(Z,.055*sin(t*pi))))
    def c(i,j,p,n):
        edge=.23*(abs(n[2])<.51)
        return (*tint(tone,.92+edge+.09*ts[i]),SHEATH)
    s.tube(path,[(w*a,(.026 if secondary else .035)*(.4+.6*a)) for a in width],
           6 if not lod else 4,bind,c,across=across,repeat=2.42)
    if not lod and not secondary:
        mid=[add(p,mul(Z,.032)) for p in path[:-1]]
        s.tube(mid,[(.023,.014),(.021,.015),(.012,.009),(.007,.005)],4,
               bind,(*tint(SHAFT,.81),SHEATH),across=across)


# Distance from midline, leading edge, trailing edge, camber axis and depth.
PROFILE=[(.74,2.41,-2.14,.37,.45),(2.05,2.19,-3.15,.51,.43),
         (3.65,2.18,-3.57,.55,.37),(5.9,2.48,-3.39,.59,.31),
         (7.51,2.62,-2.98,.56,.248),(9.46,2.46,-2.76,.51,.207),
         (11.4,2.07,-2.52,.47,.182),(13.8,1.18,-2.45,.49,.15),
         (16.15,-.23,-2.81,.59,.119),(18.37,-2.,-3.85,.66,.097),
         (19.9,-3.61,-4.76,.64,.057),(20.85,-5.24,-5.44,.55,.031)]
# Origin and tip locations in the +Y half. The final long primary sweeps aft.
FAN=[(.73,7.01,-3.18,7.26,.49),(.86,7.59,-3.02,8.48,.55),
     (1.52,8.36,-2.82,9.77,.63),(1.6,9.09,-2.98,11.02,.68),
     (1.15,9.56,-3.08,12.58,.81),(.98,10.48,-3.37,14.18,.92),
     (1.11,11.53,-3.82,16.06,.92),(.96,12.47,-4.41,18.48,.85),
     (.56,13.16,-5.28,20.06,.72),(.28,13.74,-6.49,21.32,.56)]


def section(y):
    for left,right in zip(PROFILE,PROFILE[1:]):
        if y<=right[0]:
            t=max(0.,(y-left[0])/(right[0]-left[0]))
            return tuple(a+(b-a)*t for a,b in zip(left[1:],right[1:]))
    return PROFILE[-1][1:]


def upper(y,u):
    """Interpolate the gliding surface at a fractional chord, leading to trailing."""
    f,b,z,h=section(y)
    c=1.-2.*u
    sn=sqrt(max(0.,1.-c*c))
    return f+(b-f)*u,z+h*sn*(.72+.33*c)+min(.123,.69*h)*sn*sn


def coverts(s,side,bind):
    """Short feathers over the bases of the quills. Each root enters the wing.

    Two staggered rows overlap. The shallow flutes follow the swept leading
    edge instead of projecting a uniform feather pattern along the span.
    """
    for row,start,pitch,count in ((0,1.56,.689,24),(1,1.89,.476,25)):
        for i in range(count):
            root=start+pitch*i
            tip=root+(.33+.87*ramp(6.6,15.,root))*(.71 if row else 1.)
            begin=.052 if row else .235
            end=(.532 if row else .817)+.034*sin(i*1.352)+.032*sin(.337*i)
            shade=tint(mix(BASE,TEAL,ramp(7.,16.,root)),.819+.125*cos(i*.929+2.*row))
            chain=[]
            for t,wide in ((0.,.728),(.34,1.),(.772,.867),(.94,.602),(1.,.158)):
                strip=[]
                for a in (-1.,-.31,0.,.358,1.):
                    u=begin+(end-begin)*t
                    y=root+(tip-root)*t+a*pitch*.619*wide
                    x,z=upper(y,u)
                    f,b,_,_=section(y)
                    dx=(upper(y,u+.006)[1]-upper(y,u-.006)[1])/(.012*(b-f))
                    dy=(upper(y+.012,u)[1]-upper(y-.012,u)[1])/.024
                    lift=-.104 if not t else (.076+.028*row-.065*a*a+.012*cos(i*4.+t))*(1.-.49*ramp(.84,1.,t))
                    normal=unit((-dx-.077*t,side*(.157*a-dy),1.))
                    p=(x,side*y,z+lift)
                    value=(.92+.094*t+.154*(a==0.)+.264*ramp(.83,.979,t)-.17*abs(a))
                    strip.append(s.vertex(p,normal,(a*.5+.5,t),(*tint(shade,value),COVERT),bind(0,0,p)))
                if chain:
                    for j in range(4):
                        # The chord decreases in X, so opposite half-wings
                        # require opposite winding to show the same upper skin.
                        for tri in ((chain[j],strip[j],strip[j+1]),(chain[j],strip[j+1],chain[j+1])):
                            s.faces.append(tri if side>0 else tri[::-1])
                chain=strip


def wing(s,side,k):
    bind=wing_weights(k)
    seq=list(PROFILE)
    if s.lod==2:
        seq=[seq[i] for i in [0,2,4,6,7,9]]
        seq.append((21.28,-6.31,-6.49,.62,.053))
    def pigment(i,j,p,n):
        new=mix(MANTLE,TEAL,ramp(5.,15.,abs(p[1])))
        return (*tint(new,.9+.14*ramp(.4,-.01,n[2])+.06*sin(5.14*p[1]-p[0])),SHEATH)
    def camber(i,j,t,a,b):
        # The local vertical is cross(side*Y,X), reversed on the right wing.
        return a,b*(.72+.33*cos(t))-side*min(.123,.69*seq[i][-1])*sin(t)**2,.0
    s.tube([((f+b)*.5,y*side,z) for y,f,b,z,h in seq],
           [((f-b)*.5,h) for y,f,b,z,h in seq],(16,6,4)[s.lod],bind,pigment,
           across=X,fixed=mul(Y,side),repeat=2.5,sculpt=camber)
    if s.lod==2:
        return
    for i,(rx,ry,tx,ty,w) in enumerate(FAN):
        if s.lod and i not in (4,6,8,9):
            continue
        feather(s,bind,(rx,side*ry,.51-.01*i),(tx,side*ty,.45-.020*i),
                side,w*(1.16 if s.lod else 1.),tint(VANE,.77+.15*cos(i*.64)),.23*side)
    if not s.lod:
        coverts(s,side,bind)
        for i in range(8):
            y=1.31+i*.712
            p=(-.16,y*side,.54)
            tip=(-3.56-.55*sin(i*.36),side*(y+.43),.34)
            feather(s,bind,p,tip,side,.488,tint(BASE,1.+.092*sin(i)),.15*side,True)


def tail(s,side,k):
    bone="fork_"+k
    if s.lod==2:
        s.tube([(-3.89,.38*side,.23),(-6.31,.87*side,.30),(-10.23,2.52*side,.54)],
               [(.56,.16),(1.08,.11),(.14,.042)],4,bone,(*TEAL,SHEATH),fixed=mul(X,-1.))
        return
    for i in range(5):
        if s.lod and i in (1,3):
            continue
        root=(-3.51,(i*.14+.06)*side,.11+.016*i)
        apex=(-7.97-.144*i*i,(.13+i*.593)*side,.26+.076*i)
        feather(s,bone,root,apex,side,.83 if s.lod else .53,tint(TEAL,1.+.14*sin(i)),.09*side,True)


def design(lod):
    s=Skin(skeleton(),lod)
    body(s)
    for side,key in SIDES:
        wing(s,side,key)
        tail(s,side,key)
    return s
