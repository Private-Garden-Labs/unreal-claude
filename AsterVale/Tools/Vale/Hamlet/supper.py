"""Two place settings at the miller's table and a larger farm supper.

All heights are relative to the table top. The owner of a setting sits
on its -Y side. Dish profiles carry their own bands of coloured slip.
"""
from math import cos, sin, tau, pi
from Hamlet.joinery import (OAK, OILED, ASH, BRASS, INK, CREAM, RED,
                            add, dot, colour, tint, unit)
from Hamlet.handwork import cord, patch
from Hamlet.baking import loaf, bakery, CARAMEL

CHALK = colour("d3cba9")
LIME = colour("8d9f79")
SAGE = colour("53755c")
SLATE = colour("394f63")
CRUMB = colour("ce9b58")
WAX = colour("e5d1a2")


def pot(m,profile,bands,n=24,mat="lime",spout=False):
    """Turn a foot, rim and well. Blend the thrown curves but keep hard lips."""
    if len(bands)+1!=len(profile):
        raise ValueError("Slip bands must follow the pottery profile")
    def ring(i,j):
        z,r=profile[j]
        angle=tau*i/n
        x,y=cos(angle),sin(angle)
        d=.0
        if spout and z>.188:
            d=max(0.,-x)**31*min(1.,(z-.188)/.058)**2
        amount=1.+.008*sin(3.*angle+1.67)+.003*cos(9.*angle+19.*z) if mat=="lime" else 1.
        return x*(r*amount+.031*d),y*r*amount,z+.009*d
    def normal(i,j):
        h,r=profile[j]
        z,t=profile[j+1]
        a=tau*i/n
        return unit((cos(a)*(z-h),sin(a)*(z-h),r-t))
    def blend(i,j,other):
        a=normal(i,j)
        if other<0 or other>=len(bands):
            return a
        b=normal(i,other)
        return unit(add(a,b)) if dot(a,b)>.556 else a
    def slip(c,i,j):
        if mat!="lime":
            return c
        a=tau*i/n
        d=.861+.031*cos(a*5.)+.071*cos(a*3.+j*.321)+.066*cos(j*2.7+.61*sin(a*7.))
        return tint(c,d)
    for j,c in enumerate(bands):
        for i in range(n):
            ids=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
            normals=[blend(k,j,j-1 if l==j else j+1) for k,l in ids]
            patch(m,mat,[ring(k,l) for k,l in ids],[slip(c,k,l) for k,l in ids],
                  normals,[(.47*k/n,.0129*l) for k,l in ids])
    for j,side in ((0,-1),(-1,1)):
        m.face(mat,[ring(i*side,j) for i in range(n)],bands[j])


def stew(m):
    """Barley, carrots, dark beans and torn leaves in a brown stock."""
    broth=(.63,.213,.043)
    m.rod((0,0,.022),(0,0,.0375),.067,broth,"slate",26,.104)
    for i in range(26):
        a,b=i*tau/26,(i+1)*tau/26
        pts=[(r*cos(t),r*sin(t),z) for r,t,z in ((.096,a,.0377),(.104,a,.0386),(.104,b,.0386),(.096,b,.0377))]
        m.face("slate",pts,tint(broth,.648))
    # A spiral separates the ingredients. Add irregularities only after
    # their footprints are small enough to stay within the bowl.
    for i in range(23):
        angle=i*2.39996+m.rng.uniform(-.135,.135)
        r=.084*((.71+i)/23.)**.5
        col=m.rng.choice((SAGE,LIME,colour("335632")))
        with m.frame((r*cos(angle),r*sin(angle),.0375),m.rng.uniform(-160.,160.)):
            if i%5==1:
                for side in (-1,1):
                    pts=[(-.014,0.,.0004),(.002,0.,.005),(.015,0.,.002),(.001,.007*side,.001)]
                    m.face("lime",pts if side>0 else pts[::-1],tint(col,1.27 if side>0 else .719))
                m.rod((-.013,0.,.001),(.009,0.,.004),.00062,CREAM,"lime",4,caps=False)
            elif i%5==2:
                m.turned(0.,0.,-.0012,[(0.,.01),(.004,.012),(.007,.009),(.0075,.006)],
                         colour("bd5826"),"lime",8)
            else:
                colourway=colour("733528") if i%5==3 else colour("dfa558")
                radius=m.rng.uniform(.0045,.0067)
                m.rod((-.009,0.,.0001),(.009,.001,.002),radius,colourway,"lime",7,
                      radius*.816,smooth=True)
    for i in range(17):
        angle=m.rng.random()*tau
        x,y=.088*cos(angle),.088*sin(angle)
        m.rod((x,y,.0372),(x,y,.0385),.0028,CARAMEL,"lime",5,.0011)


def bowl(m,c,full):
    # A stoneware rim, a painted willow sprig repeated around the well and a foot.
    pot(m,[(0.,.062),(.011,.063),(.016,.083),(.036,.122),(.055,.142),(.06,.143),
           (.062,.136),(.058,.129),(.052,.126),(.032,.096),(.03,.092),(.026,.085),(.022,.069)],
        [c,CHALK,CHALK,c,CHALK,c,CHALK,c,CHALK,c,CHALK,CHALK],32)
    def mark(angle,radius):
        return radius*cos(angle),radius*sin(angle),.033+(radius-.096)*(.02/.03)
    for i in range(12):
        a=tau*i/12.
        for sign in (-1,1):
            base=mark(a,.1)
            lo=mark(a+sign*.016,.111)
            tip=mark(a+sign*.164,.121)
            hi=mark(a+sign*.124,.107)
            paths=[[base,lo,hi],[lo,tip,hi]]
            for tri in paths:
                m.face("lime",tri if sign>0 else list(reversed(tri)),c)
    if full:
        stew(m)
    else:
        for i in range(5):
            x,y=m.rng.uniform(-.041,.037),m.rng.uniform(-.045,.038)
            m.rod((x,y,.022),(x+.003,y,.026),.005,CRUMB,"plain",5,.002)


def spoon(m):
    # A shallow carved bowl and a tapered handle. Use the same planes below
    # to retain a slim edge in a view looking up from a low seat.
    for i in range(12):
        def p(k,s,h):
            a=tau*k/12.
            return .021*s*cos(a),.039*s*sin(a),h
        j=i+1
        for sign in (-1,1):
            shade=OAK if sign>0 else OILED
            a,b=p(i,.44,.005+.002*sign),p(j,.44,.005+.002*sign)
            x,y=p(i,1.,.017+.0013*sign),p(j,1.,.017+.0013*sign)
            for path in ([(0.,0.,.003+.0017*sign),a,b],[a,x,y,b]):
                m.face("wood",path if sign>0 else list(reversed(path)),shade)
        m.face("wood",[p(i,1.,.0157),p(j,1.,.0157),p(j,1.,.0183),p(i,1.,.0183)],ASH)
    m.rod((0.,-.032,.016),(0.,-.208,.007),.004,OAK,n=6,r2=.007)
    m.rod((0.,-.206,.007),(0.,-.226,.008),.007,OILED,n=6,r2=.005)


def pitcher(m,c):
    """Milk pitcher with a raised lip opposite the broad strap handle."""
    pot(m,[(0,.066),(.013,.072),(.039,.077),(.106,.092),(.154,.087),(.191,.069),
           (.198,.062),(.225,.053),(.238,.055),(.244,.061),(.249,.059),(.246,.052),
           (.224,.046),(.196,.054),(.169,.071),(.026,.058)],
        [c,CREAM,c,c,c,CHALK,c,c,CHALK,c,CHALK,c,c,c,c],32,spout=True)
    # A single broad handle joins the shoulder and belly without the dark
    # gaps left by using short, straight rods around the bend.
    def p(i):
        a=pi*i/17.
        return .054+.084*sin(a)+.032*i/17.,0.,.149+.066*cos(a)
    cord(m,[p(i) for i in range(18)],.009,c,profile=1.682,sides=8,mat="lime")
    for x,z in ((.055,.212),(.087,.084)):
        m.rod((x-.006,0.,z),(x+.012,0.,z),.018,tint(c,.73),"lime",10,.014,smooth=True)
    m.rod((0.,0.,.163),(0.,0.,.166),.07,CREAM,"lime",24)
    # Two narrow trails of cream slip and petal strokes below the shoulder.
    for z,r in ((.099,.091),(.122,.091)):
        m.rod((0.,0.,z),(0.,0.,z+.003),r+.001,CHALK,"lime",32,caps=False,smooth=True)
    for i in range(13):
        a=(i+.5)*tau/13.
        def pos(angle,z):
            r=.0932-.0021*abs(sin(z*22.-2.4))
            return r*cos(angle),r*sin(angle),z
        l=pos(a-.059,.111)
        h=pos(a,.1195)
        r=pos(a+.059,.111)
        b=pos(a,.104)
        m.face("lime",[l,b,r,h],tint(CHALK,.863))


def candle(m):
    """A guttered stub in a turned brass saucer."""
    pot(m,[(0.,.052),(.005,.057),(.015,.084),(.024,.091),(.022,.083),(.009,.058),(.009,.029)],
        [BRASS]*6,14,"metal")
    m.turned(0.,0.,.009,[(0.,.03),(.026,.021),(.044,.014),(.073,.017),
                         (.087,.031),(.096,.03)],BRASS,"metal",10)
    m.rod((0,0,.094),(0,0,.243),.024,WAX,"plain",12,.023)
    for i in range(6):
        x,y=.022*cos(i),.022*sin(i)
        m.rod((x,y,.241),(x,y,.183-.044*sin(i*1.516)),.006,CHALK,"plain",5,.0024)
    m.rod((0,0,.241),(-.003,0,.255),.002,INK,"plain",5)
    m.turned(-.003,0,.247,[(0,.005),(.012,.009),(.049,.001)],colour("ffb64b"),"lamp",7)


def napkin(m,c):
    """Linen draped over the edge with a doubled hem and narrow woven stripes."""
    widths=[-.205,-.196,-.19,-.183,-.179,-.14,-.098,-.055,0.,.045,.09,.112,.156,
            .174,.178,.184,.191,.2,.207]
    lengths=[(.1,.005),(-.07,.005),(-.302,.005),(-.453,.005),(-.465,-.002),(-.47,-.017),
             (-.474,-.083),(-.476,-.145),(-.477,-.151),(-.477,-.158),(-.477,-.167),
             (-.477,-.171),(-.477,-.183)]
    def corner(i,j):
        x=widths[i]
        y,z=lengths[j]
        a=max(0.,-z/.183)
        f=sin(38*x+.79*a)
        return x+.007*a*f,y+a*(.008*f+.003*sin(91.*x)),z+.009*a*sin(35*x+1.251)
    for i in range(len(widths)-1):
        for j in range(len(lengths)-1):
            u,v=i in (1,3,13,15),j in (7,9)
            col=CHALK if not u and not v else c if u!=v else tint(c,.51)
            pts=[corner(i+x,j+y) for x,y in ((0,0),(0,1),(1,1),(1,0))]
            m.face("cloth",pts,m.varied(tint(col,.733),.118))
    for k in range(22):
        x=(k-10.5)*.018
        y=-.477+.008*sin(38*x+.79)+.003*sin(91.*x)
        z=-.179+.009*sin(35*x+1.251)
        m.rod((x,y,z),(x+.004*sin(k),y-.003,z-.014-.011*cos(k)),.0023,CREAM,"cloth",4,.0012,caps=False)


def table(m, farm):
    """Seats align with the existing stools, one on each side of the table."""
    for side,x,c,angle in ((1,.419,SLATE,1.7),(-1,-.493,SAGE if farm else RED,-.9)):
        with m.frame((x,0.,0.),0. if side==1 else 180.):
            napkin(m,c)
            with m.frame((0.,-.172,.0053),angle):
                bowl(m,c,side>0)
            with m.frame((.179,-.108,.0053),-4.1):
                spoon(m)
    with m.frame((.037,-.056,0.),-9.):
        loaf(m)
    with m.frame((-.653,-.218,0.)):
        candle(m)
    with m.frame((.57,.246,0.),21.):
        pitcher(m,SAGE if farm else SLATE)
    if farm:
        with m.frame((-.969,.134,0.),-13.):
            bowl(m,RED,True)
        with m.frame((.928,-.145,0.),20.):
            pitcher(m,RED)
