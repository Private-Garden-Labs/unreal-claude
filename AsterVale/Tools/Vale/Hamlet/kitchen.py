"""Small domestic details. Wind weights use the meadow material's vertex convention."""
from math import sin,cos,tau,pi
from Hamlet.joinery import (X,Y,Z,OAK,OILED,ASH,DRIFT,SMOKED,HAY,GLAZE,RED,BRASS,IRON,
                            colour,add,mul,sub,unit,cross,length,tint)

GREEN = tuple(map(colour,("3d5328","59692d","365132","485f36","48562c","587332")))
PINKS = tuple(map(colour,("a13843","ac4a51","c57865","833842","b95350")))
BLUES = tuple(map(colour,("787192","5e5e8a","9889a3","656185")))
SOIL = colour("292118")


def leaf(m,anchor,angle,size,col,width=.326,drop=.227,weight=.132):
    """Fold a pointed leaf around its midrib. Alpha weights the valley gusts."""
    along,normal = (cos(angle),sin(angle),0),(-sin(angle),cos(angle),0)
    def p(a,b,h):
        return add(anchor,mul(add(add(mul(along,a),mul(normal,b)),mul(Z,h)),size))
    tip,mid = p(1.,0.,drop),p(.451,0.,drop*.65+.16)
    for sign in (-1,1):
        a,b = p(.247,sign*width*.83,.132),p(.599,sign*width,.197+drop*.52)
        tone = tint(col,1. if sign>0 else .863)
        for points in ([anchor,a,mid],[a,b,mid],[b,tip,mid]):
            m.face("meadow",points if sign<0 else list(reversed(points)),(*tone,weight))


def blossom(m,point,r,shade,weight):
    n = m.rng.randint(5,7)
    a = m.rng.uniform(0.,tau)
    axis = unit((cos(a),sin(a),m.rng.uniform(.455,1.9)))
    side = unit(cross(Z,axis))
    face = cross(axis,side)
    def p(angle,d,h):
        v = add(mul(side,d*cos(angle)),mul(face,d*sin(angle)))
        return add(point,mul(add(v,mul(axis,h)),r))
    for k in range(n):
        a = (k+.2)*tau/n
        arc = tau/n
        lift = m.rng.uniform(.153,.477)
        petal = [point,p(a-arc*.42,.61,.112),p(a-arc*.26,1.,lift),
                 p(a+arc*.16,1.063,lift+.07),p(a+arc*.43,.581,.151)]
        for j in range(1,len(petal)-1):
            m.face("meadow",[point,petal[j],petal[j+1]],(*m.varied(shade,.075),weight))
    m.rod(point,add(point,mul(axis,r*.254)),r*.248,(*colour("cc8c35"),weight),"meadow",7,r*.194)


def shoot(m,p,h,flower):
    rng = m.rng
    a = rng.uniform(0.,tau)
    bend = h*rng.uniform(.21,.56)
    c = rng.choice(GREEN)
    def stem(f):
        return add(p,(cos(a)*bend*f**1.25,sin(a)*bend*f**1.25,h*f))
    for j in range(5):
        lo,hi = stem(j*.2),stem(j*.2+.2)
        m.rod(lo,hi,.0022,(*c,.021*j),"meadow",4,.0016,caps=False)
        if j<4:
            for side in (-1,1):
                leaf(m,hi,a+side*1.6+j*2.35,rng.uniform(.042,.101),
                     rng.choice(GREEN),width=.36 if flower else .224,drop=rng.uniform(-.26,.42),weight=.034*j+.035)
    if flower:
        t = stem(1.)
        for k in range(3):
            off = add(t,(.018*cos(a+k*2.094),.018*sin(a+k*2.094),rng.uniform(-.008,.021)))
            m.rod(t,off,.0017,(*c,.14),"meadow",4,.0011,caps=False)
            blossom(m,off,rng.uniform(.014,.029),flower,.156)


def trough(m,herbs=False):
    """Origin on facade at pavement datum and sill centre. V points outward."""
    for side in (-1,1):
        x = side*.432
        m.box("metal",x,.166,.797,.041,.417,.027,IRON)
        m.beam((x,.054,.555),(x,.335,.785),.028,.028,IRON,"metal")
        m.box("wood",side*.593,.219,.891,.034,.318,.188,OILED,.004)
    for k in range(2):
        m.box("wood",0,.378,.855+.091*k,1.198,.029,.087,m.varied(DRIFT),.006)
    m.box("wood",0,.243,.814,1.205,.287,.032,OILED)
    m.box("plain",0,.258,.907,1.152,.231,.104,SOIL)
    for side in (-1,1):
        for h in (.854,.947):
            m.rod((side*.565,.387,h),(side*.565,.397,h),.011,IRON,"metal",7)
    for k in range(22):
        x = (k%11-5)*.108+m.rng.uniform(-.026,.026)
        v = .219+.112*(k//11)
        h = m.rng.uniform(.139,.402)
        flower = m.rng.choice(BLUES if herbs else PINKS) if k%3 or k==0 else None
        shoot(m,(x,v,.95),h,flower)
    for k in range(7):
        x = (k-3)*.153
        z = m.rng.uniform(.218,.391)
        for i in range(6):
            def point(t):
                return x+.084*sin(4*t+k),.338+.128*sin(t*2.011),.994-z*t*t
            p,q = point(i/6),point((i+1)/6)
            m.rod(p,q,.003,(*GREEN[1],.027*i),"meadow",4,caps=False)
            leaf(m,q,(-.713 if i%2 else .691)+pi/2,.095,m.rng.choice(GREEN),.391,-.464,.024*i+.041)


def hook_rail(m):
    """Dried herbs and two brass measures. Origin on interior wall."""
    m.box("wood",0,.021,1.94,1.273,.071,.122,OAK,.011)
    for i in range(5):
        x = (i-2)*.24
        m.rod((x,0.,1.93),(x,.165,1.979),.015,OILED,n=7)
        if i in (0,3):
            m.rod((x,.133,1.97),(x,.152,1.716),.013,BRASS,"metal",7)
            m.rod((x,.118,1.697),(x,.184,1.697),.081,BRASS,"metal",13,.103)
            m.rod((x,.184,1.697),(x,.187,1.697),.089,colour("62452d"),"metal",13)
        else:
            for k in range(7):
                angle = k*tau/7
                p = (x,.128,1.957)
                q = (x+.067*cos(angle),.152+.069*sin(angle),1.566+m.rng.uniform(-.128,.104))
                m.rod(p,q,.0034,HAY,n=4)
                for j in range(5):
                    a = add(p,mul(sub(q,p),.49+.122*j))
                    b = add(a,(.049*cos(angle+j*1.83),.049*sin(angle+j*1.83),-.076))
                    col = m.rng.choice((colour("777347"),colour("959261"),colour("5c6137")))
                    m.rod(a,b,.012,col,"plain",5,.002)
            m.rod((x,.128,1.874),(x,.128,1.912),.026,SMOKED,n=8)


def net(m):
    """A seine spread over the keeper's front rail to dry."""
    def point(u,v):
        x = 1.279+u*1.923
        z = 1.251-.621*v-.052*sin(6.281*u+1.5)*v
        return x,1.324+.062*sin(9.*u+v)*v,z
    for i in range(28):
        for j in range(5):
            p = point((i+j%2*.5)/28,j/5)
            for k in (0,1):
                u=(i+k-.5*(1-j%2))/28
                if 0.<u<1.:
                    q = point(u,(j+1)/5)
                    m.rod(p,q,.003,colour("5f5339"),"cloth",4,caps=False)
    for k in range(14):
        x,y,z = point(k/14,0.)
        m.rod((x,y,z),point((k+1)/14,0.),.008,HAY,n=6)
        m.rod((x+.036,y,z),(x+.1,y,z),.031,m.varied(ASH),n=8,r2=.034)
    for k in range(28):
        m.rod(point(k/28,1.),point((k+1)/28,1.),.006,HAY,"cloth",5,caps=False)
    for k in range(5):
        a=point((k+.426)/5.,1.)
        p=add(a,(0.,0.,-.072))
        m.rod(a,p,.006,HAY,"cloth",5,caps=False)
        profile=[(-.034,.013),(-.019,.025),(.007,.03),(.029,.016),(.041,.011)]
        m.turned(*p,profile,m.varied(colour("6a6756"),.196),"wood",7)
        m.rod(add(p,(0.,0.,.019)),add(p,(0.,0.,.031)),.026,ASH,"cloth",7)
    for u in (0.,1.):
        for k in range(5):
            m.rod(point(u,k/5),point(u,(k+1)/5),.004,ASH,"cloth",4,caps=False)
