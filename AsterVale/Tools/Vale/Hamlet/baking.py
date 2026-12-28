"""Country rye and oat bread, using the existing porous aggregate and lime finishes.

Crust coordinates wrap around each loaf. Keep the end grain on the cut face
and the browning along the heel continuous when varying the dimensions.
"""
from math import cos,sin,pi,tau
from Hamlet.joinery import OILED,INK,SMOKED,CREAM,add,sub,mul,cross,unit,tint
from Hamlet.handwork import patch

BROWN=(.804,.275,.064)
CARAMEL=(.927,.461,.098)
CRUMB=(.893,.611,.339)
GROOVE=(.553,.244,.065)


def slice_face(m,center,edge,front):
    # Three gently browned bands meet the softer, paler crumb. Triangulate
    # towards the middle so the unevenly risen outline need not be convex.
    rings=[edge]
    for width in (.943,.905):
        rings.append([add(center,mul(sub(p,center),width)) for p in edge])
    for i in range(-1,len(edge)-1):
        for j,mat,outer,inner in ((0,"slate",BROWN,CARAMEL),(1,"lime",GROOVE,CRUMB)):
            points=[rings[j][i],rings[j][i+1],rings[j+1][i+1],rings[j+1][i]]
            cols=[outer,outer,inner,inner]
            patch(m,mat,points if front else points[::-1],cols if front else cols[::-1])
        corners=[center,rings[-1][i],rings[-1][i+1]]
        patch(m,"lime",corners if front else corners[::-1],[CRUMB]*3,
              uv=[(p[0]*2.1+.36,p[2]*2.1+.51) for p in (corners if front else corners[::-1])])


def pores(m,y,s,side):
    """Small ragged tears formed when slicing across the air cells."""
    for k in range(27 if side<0 else 13):
        x=m.rng.uniform(-.09,.09)
        z=m.rng.uniform(.018,.096-.062*(x/.099)**2)
        r=m.rng.uniform(.0015,.0044)
        start=m.rng.random()*tau
        path=[]
        for i in range(6):
            a=start+tau*i/6
            path.append((s*(x+r*cos(a)),y+.00076*side,.032+s*(z+r*.752*sin(a))))
        m.face("slate",path if side<0 else path[::-1],m.varied(CARAMEL,.273))


def loaf(m):
    """Hand-cut loaf on a worn board. A floury lip curls back from each split."""
    m.box("wood",0.,0.,.016,.303,.419,.03,OILED,.011)
    m.rod((0.,.207,.016),(0.,.294,.016),.0156,OILED,n=9,r2=.014)
    m.rod((0.,.27,.029),(0.,.27,.031),.005,INK,"plain",8)
    steps=20
    # Longitudinal stations include both sides of each slash.
    body=[(-.08,1.,0.,0.),(-.063,1.027,0.,0.)]
    for y in (-.033,.026,.084):
        body.extend((y+offset,1.-.236*(y+.027),lift,spread)
                    for offset,lift,spread in ((-.019,.002,.82),(-.009,.008,1.),
                                               (-.003,-.003,1.),(.006,-.004,1.),
                                               (.012,.004,.95),(.019,.001,.79)))
    body.extend(((.121,.893,0.,.46),(.151,.706,0.,0.),(.173,.433,0.,0.),(.18,.162,0.,0.)))

    def piece(stations,heels):
        count=len(stations)
        def arch(i,j):
            y,s,lift,spread=stations[j]
            a=pi*i/steps
            v=sin(a)
            u=cos(a)
            rough=.00164*sin(7.*a+57.*y)+.00146*cos(4.*a+78.*y)
            x=(.122*u*(.902+.171*v)+.0023*sin(6.*a))*s
            height=.118*v**.748*(1.+.037*cos(3*a+1.683))+.006*v*sin(34*y)
            return x,y+.117*x*spread,.032+s*(height+(lift+rough)*v)
        grid=[[arch(i,j) for i in range(steps+1)] for j in range(count)]
        def point(i,j):
            return grid[max(0,min(count-1,j))][max(0,min(steps,i))]
        def normal(i,j):
            return unit(cross(sub(point(i,j+1),point(i,j-1)),sub(point(i+1,j),point(i-1,j))))
        def bake(i,j):
            v=sin(pi*i/steps)
            gain=.39+.767*v+.126*sin(.622*i+.927*j)+.034*cos(.724*i-1.715*j)
            return tint(BROWN,gain)
        for j in range(count-1):
            split=(stations[j][2]==.008 or stations[j][2]<0.)
            for i in range(steps):
                ids=((i,j),(i,j+1),(i+1,j+1),(i+1,j))
                pts=[point(k,l) for k,l in ids]
                cut=split and 3<=i<steps-3
                cols=[tint(CARAMEL,.65 if stations[l][2]<0. else .948) if cut else bake(k,l) for k,l in ids]
                smooth=[normal(k,l) for k,l in ids]
                uv=[(k*1.67/steps,3.8*point(k,l)[1]+.521) for k,l in ids]
                patch(m,"lime" if cut else "slate",pts,cols,smooth,uv)
            m.face("slate",[point(0,j),point(steps,j),point(steps,j+1),point(0,j+1)],SMOKED)
        for side in (-1,1):
            j=0 if side<0 else count-1
            y,s=stations[j][:2]
            if side<0 or heels:
                slice_face(m,(0.,y,.032+s*.0476),grid[j],side<0)
                pores(m,y,s,side)
            else:
                for i in range(steps):
                    m.face("slate",[(0.,y,.039),point(i+1,j),point(i,j)],BROWN)
                m.face("slate",[(0.,y,.039),point(0,j),point(steps,j)],BROWN)

    for y,t,s,yaw in ((-.188,.019,.814,-3.92),(-.141,.028,.945,4.87)):
        with m.frame((0.,y,0.),yaw):
            piece(((0.,s,0.,0.),(t,s+.027,0.,0.)),True)
    piece(body,False)
    for i in range(27):
        x=m.rng.choice((-1,1))*m.rng.uniform(.112,.144)
        y=m.rng.uniform(-.195,.172)
        r=m.rng.uniform(.0017,.0049)
        m.rod((x,y,.031),(x+.002,y,.031+r),r,m.varied(CARAMEL,.23),"slate",5,.53*r)


def bakery(m):
    """Different rises, cuts, flour dust and a seeded oval for the market."""
    shapes=(
        (-.42,.253, .147,.109,.114, 7.,(.671,.21,.057),(1,19)),
        (-.089,.242,.134,.139,.161,-10.,(.971,.376,.101),(3,12,21,30)),
        (.263,.224,.183,.118,.128,22.,(.842,.279,.087),(9,27)),
        (.617,.23,.118,.127,.097,-15.,(.898,.419,.118),(2,11,20,29)),
    )
    profile=((0.,.744),(.095,.914),(.268,.999),(.471,.983),(.602,.921),
             (.771,.783),(.866,.666),(.954,.462),(.989,.248),(.998,.09))
    n=36
    last=len(profile)-1
    for number,(u,v,w,d,h,yaw,crust,scores) in enumerate(shapes):
        with m.frame((u,v,.0057),yaw):
            def point(i,j):
                j=max(0,min(last,j))
                a=tau*i/n
                k,r=profile[j]
                seam=.011*sin(pi*j/last)**2 if i%n in scores and j>2 else 0.
                r*=1.+.041*cos(a*3.+yaw)+.014*sin(a*7.+j)
                z=k*h+.003*sin(5.*a+.073*yaw)*k
                return (r*w-seam)*cos(a),(r*d-seam)*sin(a),z-k*seam*.87
            def normal(i,j):
                return unit(cross(sub(point(i+1,j),point(i-1,j)),sub(point(i,j+1),point(i,j-1))))
            def tone(i,j):
                gain=(.351,.571,.898,1.094,1.11,1.047,.925,.821,.802,.935)[j]
                return tint(crust,gain*(1.+.142*sin(3.*i+7.*j)+.053*cos(.392*i+3.*j)))
            for i in range(n):
                for j in range(last):
                    ids=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
                    uv=[(a*1.93/n,b*.055) for a,b in ids]
                    patch(m,"slate",[point(*p) for p in ids],[tone(*p) for p in ids],
                          [normal(*p) for p in ids],uv)
                m.face("slate",[(0.,0.,h),point(i,last),point(i+1,last)],crust)
                m.face("slate",[(0.,0.,0.),point(i+1,0),point(i,0)],SMOKED)
            for i in scores:
                for j in range(3,last):
                    def mark(k,side):
                        t=(.138 if k in (3,last) else .483)+.071*sin(i+3*k+side)
                        p=add(mul(point(i,k),1.-t),mul(point(i+side,k),t))
                        return add(p,mul(normal(i,k),.00121))
                    for side in (-1,1):
                        pts=[point(i,j),mark(j,side),mark(j+1,side),point(i,j+1)]
                        pts[0]=add(pts[0],mul(normal(i,j),.00084))
                        pts[-1]=add(pts[-1],mul(normal(i,j+1),.00084))
                        m.face("lime",pts if side>0 else pts[::-1],m.varied(GROOVE if side<0 else CARAMEL,.13))
            if number==2:
                for i in range(41):
                    a=m.rng.randrange(n)
                    if a in scores:
                        continue
                    p=point(a,m.rng.randrange(4,last))
                    m.rod(add(p,(-.004,0,.001)),add(p,(.004,.003,.002)),.0018,CREAM,"lime",5,.0029)
