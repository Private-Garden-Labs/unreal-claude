"""Reference-head fittings for the three residents, in metres above the head pivot.

+Y points forward on both project rigs. The editor converts this one component
frame into the local head coordinates at authoring time. No rig edit is needed.
"""
from math import cos,sin,pi,tau
from Hamlet.joinery import Design,colour,tint,unit,sub,cross,add,mul

STRAW = colour("ab854f")
RIBBON = colour("713729")
FELT = colour("3a4242")
BAND = colour("252d30")
WOOL = colour("3c5064")
LINEN = colour("c0ad89")


def surface(m,point,count,rows,shade,inside=False,sharp=False):
    """Sweep a periodic, possibly noncircular fabric cross section."""
    def normal(i,t):
        u = sub(point(i,t+.003),point(i,t-.003))
        v = sub(point(min(rows,i+.004),t),point(max(0.,i-.004),t))
        return unit(cross(v,u) if inside else cross(u,v))
    for j in range(rows):
        for i in range(count):
            s,t = tau*i/count,tau*(i+1)/count
            params = [(j,s),(j,t),(j+1,t),(j+1,s)]
            if inside:
                params.reverse()
            col = shade(i,j,(s+t)*.5) if callable(shade) else shade
            points = [point(k,a) for k,a in params]
            normals = None if sharp else [normal(k,a) for k,a in params]
            m.face("cloth",points,col,[(a*.15,k*.048) for k,a in params],normals)


def profile(points,i):
    a = min(int(i),len(points)-2)
    return tuple(p+(q-p)*(i-a) for p,q in zip(points[a],points[a+1]))


def trim(m,point,n,r,c):
    for i in range(n):
        m.rod(point(i*tau/n),point((i+1)*tau/n),r,c,"cloth",6,caps=False,smooth=True)


def field(m):
    # A bent straw brim with an edge binding and alternating rows of plait.
    def brim(i,t):
        a=i/11.
        wave = .009*sin(3*t-.42)+.006*sin(2*t+.45)
        front=max(0.,sin(t))
        lift=.029*front**3*a*a+.011*cos(2*t+.6)*a**4
        return (.087+.122*a)*cos(t),(.118+.086*a)*sin(t),.108-.019*a*a+wave*a+.008*sin(t)+lift
    def shade(k,j,t):
        return tint(STRAW,.863+.104*((k+j)%2)+.068*sin(j*4.1+t*.72))
    surface(m,brim,56,11,shade,inside=True)
    surface(m,brim,56,11,tint(STRAW,.713))
    trim(m,lambda t:brim(11,t),64,.0032,tint(STRAW,.681))
    trim(m,lambda t:add(brim(10.43,t),(0.,0.,.0009)),56,.0012,tint(STRAW,.57))
    crown = [(.101,.09,.126),(.112,.096,.132),(.145,.097,.123),
             (.184,.085,.109),(.204,.073,.083),(.211,.045,.061),(.212,.004,.006)]
    def shape(i,t):
        z,x,y = profile(crown,i)
        return x*cos(t),y*sin(t),z+.009*sin(t)*(1.-i/6.)-.003*sin(t*3.)*i/6.
    surface(m,shape,44,6,shade)
    m.rod((0,0,.209),(0,0,.212),.009,STRAW,"cloth",9)
    def tape(i,t):
        x,y,z = shape(.59+i*.71,t)
        return x*1.024,y*1.024,z
    surface(m,tape,52,2,RIBBON)
    trim(m,lambda t:tape(2,t),52,.00139,tint(RIBBON,1.31))
    for side in (-1,1):
        m.rod((.098,0,.129),(.096,.028*side,.135),.006,RIBBON,"cloth",9,.013)


def mill(m):
    # A compact eight-panel working cap with a shaded peak, welt and covered button.
    cr = [(.087,.095,.111,-.004),(.101,.102,.117,0.),(.118,.108,.13,.006),
          (.136,.11,.14,.012),(.157,.104,.128,.004),(.175,.087,.104,-.002),
          (.192,.062,.071,-.009),(.198,.012,.014,-.011)]
    def point(i,t):
        z,x,y,d = profile(cr,i)
        fold = 1.+.017*cos(t*8.+pi)
        lift=.011*sin(t)*(1.-i/7.)-.005*cos(t*2.)*i/7.
        return x*cos(t)*fold,d+y*sin(t)*fold,z+lift-.013*max(0.,sin(t))*sin(pi*i/7.)
    surface(m,point,56,7,lambda k,j,t:BAND if j<2 else tint(FELT,.901+.128*((k//7)%2)+.046*sin(j*.74+k*1.889)))
    trim(m,lambda t:point(1,t),56,.0017,tint(BAND,1.53))
    m.rod((0,-.011,.193),(0,-.011,.203),.013,BAND,"cloth",12,.01,smooth=True)
    for k in range(8):
        t = k*tau/8
        for j in range(2,7):
            m.rod(point(j,t),point(j+1,t),.0014,tint(FELT,.71),"cloth",5,caps=False)
    def visor(f,b):
        x = .096*f
        y = .044+.108*(1.-f*f)**.72*b
        return x,y,.108-.022*f*f-.009*b
    for i in range(22):
        a,b = (i-11)/11,(i-10)/11
        points = [visor(a,0),visor(b,0),visor(b,1),visor(a,1)]
        if i==0:points=points[:3]
        if i==21:points.pop(1)
        m.face("cloth",points,tint(FELT,.84))
        m.face("cloth",list(reversed(points)),BAND)
        m.rod(visor(a,1),visor(b,1),.0025,BAND,"cloth",6,caps=False)
        if 2<i<19:
            m.rod(add(visor(a,.937),(0.,0.,.0008)),add(visor(.33*a+.67*b,.937),(0.,0.,.0008)),
                  .0009,tint(LINEN,.372),"cloth",4,caps=False)


def keeper(m):
    # Indigo bonnet tied clear of the face and gathered at the back over the braid.
    crown = [(.056,.097,.141,-.026),(.079,.102,.14,-.024),(.106,.101,.132,-.013),
             (.157,.089,.111,-.005),(.184,.066,.079,-.002),(.199,.027,.039,-.002),(.2,.006,.007,-.002)]
    def point(i,t):
        z,x,y,d = profile(crown,i)
        wave = .003*sin(13*t+i*.35)*(1.-i/6.)
        h = .052*sin(t)*(1.-i/6.)**2 + .004*sin(9*t+i)*(.11+i/6.)
        return (x+wave)*cos(t),d+(y+wave)*sin(t),z+h
    surface(m,point,48,6,lambda k,j,t:tint(WOOL,.964+.091*sin(13*t+j*.52)))
    m.rod((0,-.002,.196),(0,-.002,.201),.009,WOOL,"cloth",9)
    def hem(i,t):
        x,y,z=point(i*.72,t)
        return x*1.023,(y+.011)*1.023-.011,z
    surface(m,hem,64,1,LINEN)
    trim(m,lambda t:hem(1,t),64,.0018,tint(WOOL,.74))
    def rim(t,h):
        x,y,z = hem(0,t)
        return x*(1.+.074*h),y+.033*sin(t)**2*h,z+.016*sin(t)*h
    for k in range(30):
        a,b=pi*k/30,pi*(k+1)/30
        pts = [rim(a,0.),rim(a,1.),rim(b,1.),rim(b,0.)]
        m.face("cloth",pts,LINEN)
        m.face("cloth",list(reversed(pts)),tint(LINEN,.78))
        m.rod(rim(a,1.),rim(b,1.),.0017,WOOL,"cloth",6,caps=False)
        if 1<k<28:
            m.rod(add(rim(a,.73),(0.,.0006,.0006)),add(rim(.367*a+.633*b,.73),(0.,.0006,.0006)),
                  .0009,BAND,"cloth",4,caps=False)
    for side in (-1,1):
        def ribbon(i,s):
            t=i/8
            return .014*s+.052*side*t,-.162-.033*sin(t*3.1),.022-.128*t+.01*side
        for i in range(8):
            pts=[ribbon(i,-1),ribbon(i,1),ribbon(i+1,1),ribbon(i+1,-1)]
            m.face("cloth",pts,WOOL)
            m.face("cloth",list(reversed(pts)),tint(WOOL,.84))


def collection():
    d=Design("Headwear",173)
    for name,method in [("FieldHat",field),("MillCap",mill),("KeeperBonnet",keeper)]:
        method(d.mesh(name,False))
    return d
