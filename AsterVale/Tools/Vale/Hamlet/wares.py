"""Fittings shared between the mill, homes, workshop and open stalls."""
from math import cos, sin, tau, pi
from Hamlet.joinery import (Design, X, Y, Z, OAK, OILED, SMOKED, DRIFT, ASH, HAY, STONE, MOSS,
                            PINE, RUST, INDIGO, IRON, BRASS, INK, PARCHMENT, RED, CREAM, GLAZE,
                            WHITE, add, sub, mul, cross, unit, length, tint, colour)


def billet_stack(m):
    """1.76 m log crib. Back at -Y, sheltered end grain faces +Y."""
    for x in (-.81,.81):
        for y in (-.22,.22):
            top = 1.27 - y*.32
            m.post(x,y,-.12,top,.072,c=DRIFT,chamfer=.006)
            m.box("rock",x,y,.015,.153,.15,.13,STONE,.013)
        m.beam((x,-.31,1.37),(x,.31,1.17),.085,.087,OILED)
        m.beam((x,-.21,.17),(x,.21,1.05),.042,.065,OAK)
    for y in (-.2,.2):
        m.box("wood",0,y,.145,1.74,.094,.10,OAK)
    for k in range(9):
        x = (k-4)*.195
        m.beam((x,-.36,1.44),(x,.36,1.21),.192,.048,m.varied(DRIFT),"wood",.004)
    for row in range(6):
        count = 9 - row%2 - (max(0,row-3))
        for i in range(count):
            if row == 5 and i < 2:
                continue
            x = (i-(count-1)*.5)*.165 + m.rng.uniform(-.011,.011)
            z = .269 + row*.144 + m.rng.uniform(-.007,.007)
            r = m.rng.uniform(.076,.091)
            y = m.rng.uniform(.225,.318)
            side = m.varied(m.rng.choice((SMOKED,OILED,DRIFT)))
            m.rod((x,-.245,z),(x,y,z),r,side,n=8,r2=r*.94)
            m.rod((x,y,z),(x,y+.004,z),r*.78,m.varied(ASH,.25),n=8)
            if (i+row)%3 == 0:
                m.rod((x,y+.004,z),(x,y+.006,z),r*.32,m.varied(OAK),n=7)


def lantern(m):
    """Wall hook at the origin. The pane receives the valley's daylight parameter."""
    m.box("metal",0,.013,.154,.073,.026,.26,IRON)
    m.beam((0,.026,.26),(0,.247,.26),.018,.027,IRON,"metal")
    m.rod((0,.04,.109),(0,.194,.26),.012,IRON,"metal",7)
    m.rod((0,.216,.26),(0,.216,.154),.022,BRASS,"metal",8)
    m.turned(0,.216,0,[(-.126,.083),(.108,.109)],colour("ffbb65"),"lamp",6)
    m.turned(0,.216,0,[(.095,.135),(.111,.139),(.173,.052),(.187,.045)],IRON,"metal",12)
    m.turned(0,.216,0,[(-.171,.035),(-.145,.096),(-.12,.10)],IRON,"metal",12)
    for i in range(6):
        a,b = cos(tau*i/6), sin(tau*i/6)
        m.rod((.086*a,.216+.086*b,-.127),(.112*a,.216+.112*b,.103),.006,IRON,"metal",5)


def sack(m,x,y,z,size=1.,shade=CREAM,stitch=RED,*,compact=False,suspended=False):
    """Weathered flax with a double woven band, gathered neck and folded-open mouth.

    Floor pivot. The hoist version meets its ring at 0.616 * size metres.
    Compact loads omit individual stitches and one turn of cord.
    """
    rings=[(0.,.162),(.012,.194),(.035,.212),(.055,.200),(.078,.219),
           (.114,.212),(.146,.224),(.179,.218),(.212,.221),(.228,.222),
           (.241,.221),(.251,.221),(.31,.220),(.361,.217),(.424,.203),
           (.482,.184),(.534,.15),(.574,.114),(.598,.08),(.616,.05),
           (.628,.052),(.651,.073),(.69,.091)]
    if compact:
        rings=[rings[i] for i in (0,2,3,4,6,8,9,10,11,13,15,17,19,20,22)]
    n=14 if compact else 22
    tilt=m.rng.uniform(-.082,.071)
    height=m.rng.uniform(.868,1.043)
    phase=m.rng.uniform(0.,tau)
    base=tint(m.varied(shade,.17),.355)
    if suspended:
        tilt,height=0.,1.
    stripe=tint(stitch,.63)
    count=len(rings)
    sole=0. if suspended else 1.
    def centre(a):
        u=min(1.,a/.616)
        return x+size*tilt*a,y+size*.038*sin(phase)*u*u*sole,z+size*height*a

    def fold(i,j):
        a,b=rings[i]
        t=tau*j/n
        u=min(1.,a/.616)
        throat=max(0.,(u-.57)/.43)
        lip=max(0.,(a-.63)/.06)
        hem=max(0.,1.-a/.19)
        ease=sin(pi*u)
        # Diagonal pleats pull the shoulder up into the tie. The bottom
        # relaxes onto the floor with shorter, opposing creases.
        draw=5.*t+phase+1.54*u+.38*sin(2*t-phase)
        flutes=sin(draw)+.46*cos(2.*draw+.3)
        pinch=max(0.,sin(draw))**3
        pucker=(.008*ease+.026*throat*(1.-.72*throat)+.016*lip)
        furrow=sin(4*t+17.*a+phase)+.39*cos(7*t-22.*a-phase)
        crease=.016*hem*sole*furrow
        crease+=.011*ease*cos(3*t-phase-4.*a)+.004*ease*sin(7*t+phase+19.*a)
        crease+=.008*ease*cos(2.*t+phase+4.*a)-pucker*flutes
        # Slacken one side of the folded cloth without flattening the stripe.
        lift=(.019*sin(2.*t+phase)+.009*cos(3*t-phase+7.*a))*ease
        lift+=.013*sin(4*t+phase)*sin(min(a/.265,1.)*pi)*sole
        lift+=lip*(.034*sin(3*t+phase)+.011*cos(5*t-phase))
        r=b+crease
        dx=r*cos(t)*(1.+.043*cos(phase)*ease)
        dy=r*sin(t)*(.937-.047*sin(phase)*ease)
        # A patchy dark tide at the base, abraded seams and pushed-in
        # pockets under the tie are in the linen itself, independent of UVs.
        damp=max(0.,1.-a/(.122+.036*cos(3*t+phase)+.023*sin(5*t-phase)))
        shadow=max(0.,min(1.,pinch*(.32*ease+.41*throat)))
        tone=.89+.079*sin(3*t+phase+8*a)+.057*cos(8*t-18*a)
        tone*=1.-.64*damp*sole
        tone*=1.-.24*throat-shadow*.74
        if a==.055:
            tone*=.69
        if a==.616:
            tone*=.66
        if i==count-1:
            tone*=1.33
        return add(centre(a),mul((dx,dy,height*lift),size)),tone

    points=[[fold(i,j) for j in range(n)] for i in range(count)]
    def at(i,j):
        return points[i][j%n][0]
    def normal(i,j):
        axis=sub(at(min(count-1,i+1),j),at(max(0,i-1),j))
        return unit(cross(sub(at(i,j+1),at(i,j-1)),axis))
    for i in range(count-1):
        col=stripe if rings[i][0] in (.212,.241) else base
        for j in range(n):
            ids=((i,j),(i,j+1),(i+1,j+1),(i+1,j))
            m.face("cloth",[at(a,b) for a,b in ids],col,
                   [(1.37*b/n+phase,.91*rings[a][0]) for a,b in ids],
                   [normal(a,b) for a,b in ids])
            m.sections["cloth"].colours[-4:]=[tint(col,points[a][b%n][1]) for a,b in ids]
    # The mouth doubles back on itself. Leave a shadowed hollow, with
    # a bright narrow edge where the two layers of canvas meet.
    def lip(j):
        a=.69
        p=at(count-1,j)
        q=sub(p,centre(a))
        return add(centre(a),(.887*q[0],.887*q[1],q[2]-.003*size))
    def lining(j):
        return add(centre(.625),mul((cos(tau*j/n),sin(tau*j/n),0.),.035*size))
    for j in range(n):
        k=j+1
        m.face("cloth",[at(0,k),at(0,j),centre(0.)],tint(base,.46))
        m.face("cloth",[at(count-1,j),at(count-1,k),lip(k),lip(j)],tint(base,1.184))
        m.face("cloth",[lip(j),lip(k),lining(k),lining(j)],tint(base,.385))
        m.face("cloth",[lining(j),lining(k),centre(.625)],tint(base,.134))

    def knot(k,h=.616,r=.059):
        a=tau*k/18.
        return add(centre(h),mul((r*cos(a),.945*r*sin(a),.003*sin(3*a+phase)),size))
    for j in range(18):
        m.rod(knot(j),knot(j+1),.01*size,OILED,n=5,caps=False)
    # Keep a fixed number of random draws per sack. Changing the density of
    # the stitches must never move a nearby chair, fruit basket or stair.
    state=m.rng.getstate()
    if not compact:
        for j in range(18):
            m.rod(knot(j,.625,.058),knot(j+1,.625,.058),.007*size,OAK,n=5,caps=False)
        # Two raised, rolled edges down the warp. The near side also shows
        # a pale hand stitch across the seam at uneven intervals.
        for j in (0,n//2):
            side=1. if j==0 else -1.
            for i in range(count-4):
                a,b=[add(at(k,j),(.002*size*side,0.,0.)) for k in (i,i+1)]
                m.rod(a,b,.0048*size,tint(base,.55),"cloth",4,caps=False)
                if side<0 and i in (1,3,5,7,9,12,13,14,15,16,17):
                    q=mul(add(a,b),.5)
                    m.rod(add(q,mul((-.0055,-.009,-.002),size)),add(q,mul((-.0055,.009,.002),size)),
                          .0024*size,tint(CREAM,.63),"cloth",4,caps=False)
    for i in (-1,1):
        a=knot(9)
        b=add(a,mul((-.034,.012*i,-.023),size))
        c=add(b,mul((-.068,.019*i,-.013*i-.05),size))
        m.rod(a,b,.009*size,OAK,n=5,caps=False)
        m.rod(b,c,.006*size,OILED,n=5,r2=.009*size)
        if not compact:
            d=add(c,mul((-.034,.008*i,-.039),size))
            m.rod(c,d,.008*size,DRIFT,n=5,r2=.011*size)
    m.rng.setstate(state)


def cask(m,x=0.,y=0.,z=0.,s=1.,c=OAK,open_top=False):
    """A coopered barrel with staves, hoops, and a pegged head."""
    profile = [(0,.232),(.11,.259),(.37,.283),(.57,.276),(.75,.245),(.79,.232)]
    for i in range(18):
        a,b = i*tau/18+.005,(i+1)*tau/18-.005
        tone = m.varied(c,.20)
        for (h0,r0),(h1,r1) in zip(profile,profile[1:]):
            vertices = [(x+r*s*cos(t), y+r*s*sin(t), z+h*s)
                        for h,r,t in ((h0,r0,a),(h0,r0,b),(h1,r1,b),(h1,r1,a))]
            m.face("wood",vertices,tone,[(i*.055,h0),(i*.055+.054,h0),(i*.055+.054,h1),(i*.055,h1)])
    for h,r in ((.046,.261),(.242,.282),(.539,.29),(.724,.263)):
        m.rod((x,y,z+s*h),(x,y,z+s*(h+.034)),r*s,IRON,"metal",18,caps=False)
    if open_top:
        for i in range(18):
            a,b=i*tau/18+.005,(i+1)*tau/18-.005
            def section(t,r,h):
                return x+r*s*cos(t),y+r*s*sin(t),z+h*s
            m.face("wood",[section(a,.232,.79),section(b,.232,.79),
                           section(b,.212,.79),section(a,.212,.79)],m.varied(ASH))
            m.face("wood",[section(a,.212,.79),section(b,.212,.79),
                           section(b,.229,.69),section(a,.229,.69)],m.varied(OILED))
        m.rod((x,y,z+s*.66),(x,y,z+s*.706),.228*s,colour("263a36"),"plain",18)
        return
    m.rod((x,y,z+s*.74),(x,y,z+s*.792),.233*s,DRIFT,"boards",18)
    m.rod((x+.139*s,y,z+s*.79),(x+.139*s,y,z+s*.814),.022*s,SMOKED,n=8)


def rain_butt(m):
    """The downspout ends over the open head. A brass drawcock faces the yard."""
    # A stone pad seats the lower hoop on uneven ground.
    m.rod((0,0,-.116),(0,0,.048),.276,DRIFT,"rock",12)
    cask(m,z=.048,c=DRIFT,open_top=True)
    m.rod((-.249,0,.316),(-.299,0,.316),.044,SMOKED,n=10)
    m.rod((-.292,0,.316),(-.397,0,.316),.023,BRASS,"metal",10)
    m.rod((-.397,0,.338),(-.397,0,.258),.023,BRASS,"metal",10)
    m.rod((-.349,0,.296),(-.349,0,.386),.013,BRASS,"metal",10)
    m.rod((-.349,-.047,.385),(-.349,.047,.385),.014,OILED,n=8)
    m.rod((-.397,0,.257),(-.397,0,.256),.015,INK,"metal",10)


def settle(m,burial=.018):
    """An outdoor bench. The seat sits on two pegged, splayed trestles."""
    for side in (-1,1):
        x=.503*side
        m.box("wood",x,0,.374,.076,.367,.082,OILED,.009)
        for end in (-1,1):
            m.beam((x+.073*side,.152*end,-burial),(x,.093*end,.401),.069,.074,DRIFT,chamfer=.004)
        m.box("wood",x+.046*side,0,.143,.076,.314,.073,OILED,.007)
        m.beam((x,0,.144),(x*.392,0,.401),.053,.054,OAK,chamfer=.003)
        m.rod((x+.075*side,0,.143),(x+.114*side,0,.143),.024,ASH,n=9)
    m.box("wood",0,0,.146,1.135,.069,.073,OILED,.006)
    for i in (-1,0,1):
        m.box("wood",i*.007,i*.132,.436,1.353+i*.009,.128,.052,m.varied(DRIFT),.006)
        for sign in (-1,1):
            m.rod((.503*sign,.132*i,.46),(.503*sign,.132*i,.464),.0075,IRON,"metal",7)


def basket(m,x=0.,y=0.,z=0.,s=1.,c=HAY):
    """Split willow weaves in front of one upright and behind the next."""
    def point(i,h,offset=0.):
        a=i*tau/18.
        r=s*(.157+.372*h+offset)
        return x+r*cos(a),y+r*sin(a),z+s*h
    m.rod((x,y,z),(x,y,z+.024*s),.159*s,OILED,n=18)
    for i in range(18):
        m.rod(point(i,.005),point(i,.25),.007*s,m.varied(OAK),n=5)
    for k in range(9):
        h=.019+k*.025
        shade=m.varied(c,.174)
        for i in range(18):
            r=.012*(-1 if (i+k)%2 else 1)
            pts=[point(i,h,r),point(i+1,h,-r),point(i+1,h+.024,-r),point(i,h+.024,r)]
            m.face("wood",pts,shade)
            m.face("wood",list(reversed(pts)),tint(shade,.671))
    for k in range(2):
        for i in range(36):
            h=.239+k*.015
            m.rod(point(i*.5,h),point((i+1)*.5,h),.011*s,m.varied(HAY,.065),n=6,caps=False)
    for sign in (-1,1):
        p=x+.241*s*sign
        for i in range(8):
            def arch(j):
                a=j*pi/8.
                return p,y+s*.083*cos(a),z+s*(.24+.079*sin(a))
            m.rod(arch(i),arch(i+1),.012*s,c,n=6,caps=False)


def compendium():
    library = Design("library", 997)
    billet_stack(library.mesh("BilletStack"))
    lantern(library.mesh("Lantern",False))
    cask(library.mesh("Barrel"))
    return library
