"""Trade signs, personal equipment and small pieces of hanging fabric."""
from math import cos, sin, tau, pi
from Hamlet.joinery import (OILED, OAK, DRIFT, SMOKED, HAY, IRON, BRASS, ASH, INK,
                            colour, add, sub, mul, unit, cross, tint)
from Hamlet.hearth import BLUE, LINEN, PLUM


def staff(m):
    """E-shaped enamel gauge marks every two centimetres. Origin at mean stage."""
    navy=colour("243946")
    chalk=colour("dbd5c1")
    red=colour("943d2a")
    m.box("wood",.028,0,.495,.094,.237,1.93,SMOKED,.011)
    m.box("metal",-.021,0,.502,.012,.203,1.857,IRON,.004)
    m.box("plain",-.029,0,.502,.006,.184,1.837,chalk)
    for i in range(-4,14):
        tick=navy if i<2 else red
        side=-1 if i%2 else 1
        m.box("plain",-.034,.045*side,.1*i+.05,.004,.013,.093,tick)
        for k in range(5):
            w=.061 if k%2==0 else .031
            m.box("plain",-.034,(.046+w*.5)*side-.026*side,.1*i+.01+k*.02,.004,w,.009,tick)
        for j in range((abs(i)%5)+1):
            m.box("plain",-.034,-side*(.014+j*.013),.1*i+.05,.004,.007,.051,navy)
    # A red iron tooth at the same 18 cm rise which closes the low ford.
    m.prism("metal",[(-.039,.089,.147),(-.039,.089,.213),(-.039,-.042,.18)],
            (-.009,0,0),red)
    for z in (-.402,.02,1.404):
        for side in (-1,1):
            m.rod((-.026,.078*side,z),(-.043,.078*side,z),.008,BRASS,"metal",7)
        m.box("metal",.074,0,z,.075,.32,.045,IRON)


def mill_sign(m):
    """Suspended from two bent links. Both faces carry a gilt wheel and two ears."""
    lacquer=colour("343c32")
    gold=colour("bf9854")
    m.box("metal",-.12,0,.276,.067,.117,.713,IRON,.007)
    m.box("wood",-.746,0,.511,1.293,.096,.107,OILED,.009)
    m.beam((-.15,0,-.013),(-.519,0,.478),.049,.058,IRON,"metal")
    for x in (-1.133,-.477):
        for j in range(3):
            z=.431-.061*j
            for i in range(9):
                def link(k):
                    a=tau*k/9
                    return (x+(.023*cos(a) if j%2 else 0.),0 if j%2 else .023*cos(a),z+.04*sin(a))
                m.rod(link(i),link(i+1),.006,IRON,"metal",5,caps=False)
    for i in range(5):
        h=.151
        w=(.924,1.045,1.078,1.011,.878)[i]
        m.box("wood",-.805,0,(i-2)*h-.067,w,.061,h-.002,m.varied(lacquer,.181),.006)
    for z in (-.442,.306):
        m.box("wood",-.805,0,z,.951,.088,.034,OAK,.007)
    for sign in (-1,1):
        y=sign*.036
        for side in (-1,1):
            x=-.805+.402*side
            m.box("wood",x,y,-.066,.054,.022,.746,DRIFT,.003)
            for z in (.234,-.351):
                m.rod((x,y,z),(x,y*1.516,z),.014,BRASS,"metal",8)
            # Pale arched stems and a pair of opposed rows of grains.
            def stem(t):
                return -.805+side*(.236+.073*sin(t*2.114)),y,-.308+.494*t
            for i in range(9):
                m.rod(stem(i/9),stem((i+1)/9),.005,gold,"plain",5,caps=False)
                if i<=2:
                    continue
                a=stem(i/9)
                for lean in (-1,1):
                    b=add(a,(.029*lean,0,.032))
                    m.rod(a,b,.006,gold,"plain",6,.013)
                    m.rod(b,add(b,(.008*lean,0,.036)),.013,gold,"plain",6,.002)
        def rim(k,r=.209):
            a=tau*k/24
            return -.805+r*cos(a),y,-.017+r*sin(a)
        for i in range(24):
            m.rod(rim(i),rim(i+1),.013,gold,"plain",6,caps=False)
            if not i%3:
                m.rod(rim(i,.018),rim(i,.237),.008,m.varied(gold),"plain",7,.012)
                m.rod(rim(i-.63,.234),rim(i+.53,.234),.011,gold,"plain",6)
        m.rod((-.805,0,-.017),(-.805,y*1.34,-.017),.039,BRASS,"metal",10)
        for j in range(2):
            def river(i):
                return -.805+.027*(i-11),y,-.281-.044*j+.017*sin(.717*i+j)
            for i in range(22):
                m.rod(river(i),river(i+1),.007,BLUE,"plain",5,caps=False)


def linen(m,point,nx,nz,shade,weight):
    """Keep the sewn patch, stripes and hems on the same moving surface."""
    def normal(u,v):
        du=sub(point(min(1.,u+.01),v),point(max(0.,u-.01),v))
        dv=sub(point(u,min(1.,v+.01)),point(u,max(0.,v-.01)))
        return unit(cross(du,dv))
    for j in range(nz):
        for i in range(nx):
            uv=[(i/nx,j/nz),((i+1)/nx,j/nz),((i+1)/nx,(j+1)/nz),(i/nx,(j+1)/nz)]
            c=shade(i,j)
            if j in (0,nz-1) or i in (0,nx-1):
                c=tint(c,.73)
            m.face("wash",[point(u,v) for u,v in uv],c,[(u,v*weight) for u,v in uv],
                   [normal(u,v) for u,v in uv])


def apron(m):
    """Tom's mended work apron with a loop caught on a peg and loose waist ties."""
    m.box("wood",-.138,0,0,.061,.649,.089,DRIFT,.005)
    for y in (-.237,.057,.237):
        m.rod((-.146,y,-.008),(-.294,y,.044),.015,OAK,n=9,r2=.019)
        m.rod((-.284,y,.038),(-.306,y,.048),.023,OILED,n=9)
    for side in (-1,1):
        m.beam((-.278,.057,.046),(-.218,.108*side,-.197),.019,.009,SMOKED,chamfer=.002)
    def point(u,v):
        spread=.238+.305*min(1.,max(0.,(v-.208)*8.))+.142*v
        x=-.237+.008*sin(u*15.)+v*(.049*sin(u*22.48+v*1.231)-.053)
        z=-.183-v*1.063+(u-.5)*.053+.028*v*sin(u*12.)
        return x,spread*(u-.5)+.011*(1.-v)+.026*v*v,z
    tone=colour("506672")
    def colour_at(i,j):
        if 3<=i<=8 and 13<=j<=19:
            return PLUM if i in (3,8) or j in (13,19) else colour("695048")
        if j==8 or i in (1,19):
            return colour("333d3e")
        dusty=.77+.14*cos((i+.11*j)*.72)+.119*sin(j*.47)
        if j>=20:
            dusty*=.557
        return tint(tone,dusty)
    linen(m,point,21,24,colour_at,.613)
    for side in (-1,1):
        x,y,z=point(0 if side<0 else 1,8/24)
        def tie(u,v):
            return x-.015-.037*v,y+side*(.047+.051*sin(4.21*v+side))+.031*(u-.5),z-.361*v
        linen(m,tie,2,7,lambda i,j:BLUE,.462)


def stall_cloth(m):
    """An indigo-bordered bread cloth hanging over the market counter."""
    def point(u,v):
        x=.211-.203*min(1.,v*9.)
        x-=.025+(v**.67)*(.034+.024*cos(26.*u+v))+.009*sin(u*41.+v)
        z=-max(0.,v-.1111)*.706+.013*v*sin(u*9.4)+.034*(u-.5)*v
        return x,1.219*(u-.5),z
    indigo=colour("39495d")
    def colour_at(i,j):
        if j in (13,16) or i in (2,25):
            return indigo
        if j in (14,15) and (i+2*j)%5 in (0,1):
            return PLUM
        return tint(LINEN,.617+.082*sin(.93*i))
    linen(m,point,28,18,colour_at,.552)


def creel(m):
    """Willow creel with a hinged lid, leather latch and a cork-float line."""
    def p(i,h,bias=0):
        a=tau*i/28
        r=.963+.165*sin(pi*h/.287)+bias
        return .189*r*cos(a),.128*r*sin(a),h
    for i in range(28):
        for j in range(5):
            m.rod(p(i,.057*j),p(i,.057*(j+1)),.005,DRIFT,n=4,caps=False)
    for j in range(13):
        h=j*.021
        for i in range(28):
            wrap=.04 if (i+j)%2 else -.04
            points=[p(i,h,wrap),p(i+1,h,-wrap),p(i+1,h+.019,-wrap),p(i,h+.019,wrap)]
            m.face("wood",points,m.varied(OAK if j%3 else HAY))
    for h in (.014,.28):
        for i in range(28):
            m.rod(p(i,h),p(i+1,h),.011,OILED,n=6,caps=False)
    for i in range(14):
        x=(i-6.5)*.026
        w=.247*(1-(x/.193)**2)**.5
        m.box("wood",x,0,.286,.024,w,.021,m.varied(ASH),.002)
    m.box("wood",0,-.141,.249,.037,.021,.113,SMOKED,.003)
    m.rod((0,-.146,.212),(0,-.164,.212),.011,BRASS,"metal",8)
    for k in range(14):
        def hoop(j):
            t=pi*j/14
            return .204*cos(t),.037*sin(t),.232+.218*sin(t)
        m.rod(hoop(k),hoop(k+1),.013,OILED,n=6,caps=False)
    with m.frame((.372,0.,0.)):
        def rope(i):
            a=i*tau/22
            return .122*cos(a),.101*sin(a),.008+.016*i/22
        for j in range(88):
            m.rod(rope(j),rope(j+1),.008,colour("836b48"),"cloth",6,caps=False)
        for k in range(3):
            a=k*1.921
            u,v=.084*cos(a),.084*sin(a)
            m.rod((u,v,.067),(u,v,.137),.026,ASH,n=9,r2=.017)
            m.rod((u,v,.074),(u,v,.091),.027,PLUM,"cloth",9,caps=False)


def yoke(m):
    """Ash carrying yoke resting across the rim, with hooked pail lines."""
    for side in (-1,1):
        def edge(i):
            t=i/8
            return -.648-.084*t*t,.766*t*side,.989+.116*(1.-t*t)
        for j in range(8):
            m.beam(edge(j),edge(j+1),.091-.004*j,.072-.002*j,OAK,chamfer=.006)
        a=edge(8)
        m.rod(add(a,(0,0,-.047)),add(a,(0,0,.05)),.032,IRON,"metal",8)
        b=add(a,(-.119,.163*side,-.485))
        m.rod(a,b,.012,SMOKED,n=7)
        for k in range(8):
            def hook(i):
                t=i*pi/6
                return b[0]-.041+.041*cos(t),b[1],b[2]-.057*sin(t)
            m.rod(hook(k),hook(k+1),.009,IRON,"metal",6)
    m.box("wood",-.648,0,1.071,.102,.286,.026,SMOKED,.006)
