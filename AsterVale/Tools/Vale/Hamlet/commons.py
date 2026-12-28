"""The shared pump, exchange stalls and repair sheds."""
from math import cos, sin, tau, pi
from Hamlet.joinery import (Design, X,Y,Z,OAK,OILED,SMOKED,DRIFT,ASH,HAY,STONE,MOSS,LIME,PINE,
                            RUST,INDIGO,IRON,BRASS,INK,PARCHMENT,RED,CREAM,GLAZE,WHITE,
                            add,mul,colour,tint)
from Hamlet import wares, roofs, hearth, supper


def pail(m,x,y,z):
    for k in range(14):
        a,b = k*tau/14,(k+1)*tau/14-.012
        lower = [(x+r*cos(t),y+r*sin(t),z) for r,t in ((.108,a),(.119,a),(.119,b),(.108,b))]
        upper = [(x+r*cos(t),y+r*sin(t),z+.347) for r,t in ((.152,a),(.171,a),(.171,b),(.152,b))]
        m.face("wood",upper,ASH)
        for i in range(4):
            j = (i+1)%4
            m.face("wood",[lower[i],lower[j],upper[j],upper[i]],m.varied(DRIFT))
    m.rod((x,y,z+.257),(x,y,z+.259),.141,colour("20363a"),"plain",16)
    for dz,r in ((.05,.133),(.269,.165)):
        m.rod((x,y,z+dz),(x,y,z+dz+.033),r,IRON,"metal",12,r+.007,False)
    for i in range(9):
        a,b = pi*i/9,pi*(i+1)/9
        m.rod((x+.17*cos(a),y,z+.29+.229*sin(a)),(x+.17*cos(b),y,z+.29+.229*sin(b)),.009,IRON,"metal",6)


def well():
    d = Design("well",975)
    m = d.mesh("BellWell")
    roof = d.mesh("BellWell_Roof",False)
    m.rod((0,0,-.76),(0,0,.089),1.536,STONE,"paving",20)
    m.rod((0,0,.085),(0,0,.161),1.047,ASH,"rock",20)
    # Each voussoir is a tapered stone. Mortar joints alternate between courses.
    for j in range(28):
        a,b=tau*j/28,tau*(j+1)/28
        m.prism("rock",[(r*cos(t),r*sin(t),.163) for r,t in ((.542,a),(.821,a),(.821,b),(.542,b))],
                (0.,0.,.782),DRIFT)
    for i in range(5):
        for j in range(14):
            a = (j+.5*(i%2))*tau/14+.003
            b = a+tau/14-.008
            radius = .863+(.064 if i==4 else m.rng.uniform(-.01,.018))
            z = .15+i*.169
            base = [(r*cos(t),r*sin(t),z) for r,t in ((.528,a),(radius,a),(radius,b),(.528,b))]
            m.prism("rock",base,(0,0,.165),m.varied(STONE if i!=4 else WHITE))
    m.rod((0,0,.167),(0,0,.172),.559,colour("1a3131"),"plain",16)
    for sign in (-1,1):
        m.post(0,sign*.984,.06,2.658,.181,c=OILED,chamfer=.014)
        m.box("rock",0,sign*.984,.243,.317,.291,.366,STONE,.013)
        m.box("wood",0,sign*.984,2.111,1.813,.139,.166,OAK,.009)
        for end in (-1,1):
            m.beam((0,.984*sign,1.692),(.562*end,.984*sign,2.103),.089,c=OAK)
            m.beam((0,.984*sign,2.637),(.879*end,.984*sign,2.104),.11,c=OILED)
    roofs.gable_roof(roof,.768,1.113,2.349,.723,roofs.BLUE,.144,.315,rafters=False)
    m.rod((0,-1.181,1.674),(0,1.235,1.674),.122,DRIFT,n=14)
    def winding(i):
        a = i*tau/18
        return -.135*cos(a),i*.032/18-.375,1.674-.135*sin(a)
    for i in range(18*17):
        m.rod(winding(i),winding(i+1),.017,m.varied(colour("c29558"),.062),"cloth",6,caps=False)
    m.rod((-.135,.169,.195),winding(18*17),.018,colour("c29558"),"cloth",7)
    m.beam((0,1.194,1.674),(-.071,1.194,1.366),.063,.054,IRON,"metal")
    m.rod((-.071,1.184,1.366),(-.071,1.446,1.366),.048,OAK,n=9)
    pail(m,-.811,-.955,.09)
    pail(m,.713,.831,.09)
    return d


def crate(m,x,y,z,w=.661,d=.498,h=.429):
    m.box("boards",x,y,z+.038,w,d,.076,DRIFT)
    for side in (-1,1):
        for end in (-1,1):
            m.post(x+(w/2-.038)*side,y+(d/2-.042)*end,z,z+h,.057,c=OILED)
        for k in range(3):
            zz = z+h*(k+.5)/3
            m.box("wood",x,y+side*d/2,zz,w+.047,.028,h*.276,m.varied(OAK))
            m.box("wood",x+side*w/2,y,zz,.029,d,h*.276,m.varied(ASH))


def fruit(m,x,y,z,tone):
    crate(m,x,y,z,.581,.402,.221)
    m.box("boards",x,y,z+.137,.536,.372,.059,ASH)
    for i in range(5):
        for j in range(3):
            xx = x+(i-2)*.103+m.rng.uniform(-.019,.019)
            yy = y+(j-1)*.112+m.rng.uniform(-.011,.011)
            size = m.rng.uniform(.041,.057)
            zz = z+.152+m.rng.uniform(-.014,.016)
            profile = [(0,.34),(.24,.767),(.61,.931),(1.19,1.),(1.59,.94),(1.852,.684),(1.905,.381)]
            m.turned(xx,yy,zz,[(h*size,r*size) for h,r in profile],
                     m.varied(tone,.26),n=11)
            tip = zz+1.905*size
            m.rod((xx,yy,tip-.007),(xx+.008,yy+.003,tip+.018),.003,SMOKED,n=5)
            if m.rng.random()<.30:
                a = m.rng.uniform(0.,tau)
                leaf = [(xx+r*cos(a)-v*sin(a),yy+r*sin(a)+v*cos(a),tip+h)
                        for r,v,h in ((0,0,.014),(.021,-.011,.023),(.054,0,.011),(.02,.012,.021))]
                m.face("plain",leaf,colour("455f33"))
                m.face("plain",list(reversed(leaf)),colour("596b35"))


def balance(m,x,y,z):
    m.rod((x,y,z),(x,y,z+.049),.153,BRASS,"metal",14)
    m.rod((x,y,z+.025),(x,y,z+.586),.019,BRASS,"metal",9)
    m.rod((x,y-.339,z+.527),(x,y+.339,z+.527),.014,IRON,"metal",7)
    for side in (-1,1):
        v = y+.29*side
        m.rod((x,v,z+.107),(x,v,z+.153),.083,BRASS,"metal",12,.144)
        for j in range(3):
            dx,dy = .143*cos(tau*j/3),.143*sin(tau*j/3)
            m.rod((x+dx,v+dy,z+.145),(x,v,z+.524),.004,IRON,"metal",5)


def string_of_bulbs(m,x,y,h,count):
    """Curing onions plaited into the cord hung from the stall beam."""
    top=(x,y,h)
    m.rod(top,(x+.011,y,h-.131-.078*count),.009,HAY,"cloth",6)
    for k in range(count):
        a=k*2.39
        p=x+.039*cos(a),y+.039*sin(a),h-.203-.078*k
        bulb=m.varied(colour("c89555" if k%4 else "886040"),.15)
        profile=[(-.038,.017),(-.029,.041),(-.007,.054),(.016,.052),(.044,.018),(.064,.009)]
        m.turned(*p,profile,bulb,n=9)
        m.rod(add(p,(0,0,.063)),(x,y,p[2]+.115),.009,HAY,"cloth",5,.006)
        for j in range(3):
            tip=(.014*cos(2.1*j),.014*sin(2.1*j),-.053-m.rng.random()*.011)
            m.rod(add(p,(0.,0.,-.032)),add(p,tip),.004,ASH,"cloth",4,.001,caps=False)
    for j in range(4):
        z=h-.084-j*.009
        m.rod((x,y,z),(x,y,z-.009),.022,m.varied(OILED),"cloth",8,caps=False)


def market():
    d = Design("market",171)
    m = d.mesh("Exchange")
    roof = d.mesh("Exchange_Roof",False)
    goods = d.mesh("Exchange_Wares",False)
    m.box("paving",0,0,-.321,3.966,7.372,.773,DRIFT)
    for sign in (-1,1):
        for y in (-3.347,-.948,.948,3.347):
            x = sign*1.483
            m.post(x,y,.067,2.991,.156,c=OILED,chamfer=.009)
            m.box("rock",x,y,.226,.277,.279,.335,ASH,.018)
            m.beam((x,y,2.12),(x-sign*.787,y,2.798),.106,c=DRIFT)
            m.beam((x,y,2.12),(x,y+(.679 if y<0 else -.679),2.712),.095,c=OAK)
            if sign<0:
                m.box("wood",0,y,2.794,3.428,.14,.179,OAK,.012)
                m.post(0,y,2.853,3.715,.132,c=OILED)
                for side in (-1,1):
                    m.beam((0,y,3.73),(side*1.605,y,2.834),.116,c=OAK)
        m.box("wood",sign*1.501,0,2.771,.163,7.235,.19,DRIFT)
        m.box("wood",0,sign*3.351,2.554,3.023,.141,.227,OILED)
    roofs.gable_roof(roof,1.533,3.463,2.968,.57,roofs.HEATHER,.276,.488)
    for side in (-1,1):
        y = 2.163*side
        # A two-bay exchange leaves the center open for passing through.
        with m.frame((-.832,y,.066),90.):
            hearth.table(m,0,0,0,2.323,.909,DRIFT)
            for i in range(12):
                m.box("wood",(i-5.5)*.181,.402,.393,.176,.04,.728,m.varied(OAK))
            for z in (.154,.702):
                m.box("wood",0,.44,z,2.292,.063,.078,OILED)
            m.place("Lantern",(-1.173,.694,2.012))
        with goods.frame((-.832,y,.884),90.):
            if side > 0:
                for i,count in enumerate((6,5,7)):
                    string_of_bulbs(goods,-.983+i*.176,.671,1.928,count)
                for i,tone in enumerate(("891f1d","aa6932","647438")):
                    fruit(goods,(i-1)*.685,.123,0,colour(tone))
                for i in range(4):
                    hearth.jar(goods,-.71+i*.364,-.252,0,.98,CREAM if i%2 else RED)
            else:
                for i in range(3):
                    wares.sack(goods,-.781+i*.409,-.119,0,.736,CREAM)
                # The old five loaves took eight draws each on the shared stream.
                with goods.detail(2471,legacy_draws=40):
                    supper.bakery(goods)
            # Washed linen valance with a sawtooth lower edge.
            for k in range(12):
                a = (k-6)*.198
                b = a+.196
                tone = (RED if side>0 else GLAZE) if k%2 else CREAM
                curtain = [(a,.722,1.814),(b,.722,1.814),(b,.722,1.539),((a+b)/2,.722,1.489),(a,.722,1.539)]
                goods.prism("cloth",curtain,(0,.012,0),tone)
        goods.box("wood",-.871,y+.838*side,.924,.541,.492,.084,DRIFT)
        if side < 0:
            balance(goods,-.929,y-.774,.976)
        m.place("Barrel",(1.012,y+.383,.066))
        crate(m,.916,y-.334,.066)
        crate(m,.916,y-.334,.498)
    return d


def wheel(m,x,y,z,r):
    m.rod((x,y-.113,z),(x,y+.113,z),r*.213,OILED,n=12)
    for i in range(20):
        a,b = i*tau/20,(i+1)*tau/20
        p = x+r*cos(a),y,z+r*sin(a)
        q = x+r*cos(b),y,z+r*sin(b)
        m.beam(p,q,.075,.061,OAK)
        m.beam((x+1.062*r*cos(a),y,z+1.062*r*sin(a)),(x+1.062*r*cos(b),y,z+1.062*r*sin(b)),
               .079,.019,IRON,"metal")
        if i%2==0:
            m.beam((x,y,z),p,.036,c=DRIFT)


def barrow(m):
    """A load of freshly pulled roots waiting outside the farmhouse."""
    wheel(m,0.,0.,.267,.229)
    m.rod((0,-.17,.267),(0,.17,.267),.021,IRON,"metal",9)
    for side in (-1,1):
        m.beam((.118,.114*side,.269),(-1.322,.312*side,.511),.064,.079,OILED,chamfer=.007)
        m.rod((-1.284,.308*side,.51),(-1.563,.339*side,.551),.029,DRIFT,n=9,r2=.024)
        m.rod((.011,.149*side,.267),(.011,.193*side,.267),.035,IRON,"metal",8)
        m.beam((-.928,.293*side,-.013),(-.812,.232*side,.463),.063,.055,DRIFT,chamfer=.006)
        m.beam((-.935,.293*side,.085),(-.511,.212*side,.39),.035,.04,OAK)
        for x in (-.349,-.852):
            m.beam((x,.223*side,.362),(x,.362*side,.796),.047,.048,OILED)
        for k in range(3):
            x=-.607
            y=(.253+.031*k)*side
            z=.527+k*.103
            m.box("wood",x,y,z,.756+k*.053,.032,.104,m.varied(DRIFT),.006)
            m.box("wood",x+(.372+.028*k)*side,0,z,.036,.513+.065*k,.102,m.varied(ASH),.005)
            for peg in (-.349,-.852):
                m.rod((peg,y,z),(peg,y+.039*side,z),.009,IRON,"metal",6)
    m.beam((-.846,-.256,.112),(-.846,.256,.112),.047,c=OAK)
    for x in (-.326,-.883):
        m.box("wood",x,0,.427,.071,.524,.071,DRIFT)
    m.box("boards",-.604,0,.467,.749,.511,.047,OAK)
    m.box("wood",-.602,0,.591,.712,.495,.204,SMOKED)
    for i in range(5):
        for j in range(4):
            x=-.609+(i-2)*.14+m.rng.uniform(-.014,.014)
            y=(j-1.5)*.136+m.rng.uniform(-.012,.012)
            z=m.rng.uniform(.701,.752)-.02*abs(i-2)
            profile=[(-.051,.012),(-.016,.056),(.021,.071),(.062,.063),(.077,.024)]
            m.turned(x,y,z,profile,m.varied(colour("8c4840" if i%2 else "c3ad72"),.248),n=9)
            # Attached leaves have a pale midrib and a folded blade.
            for k in range(2):
                a=k*2.88+m.rng.uniform(0.,2.7)
                leaf=[(x+r*cos(a)-v*sin(a),y+r*sin(a)+v*cos(a),z+h)
                      for r,v,h in ((0,0,.072),(.057,-.028,.137),(.138,0,.153),(.068,.026,.139))]
                m.face("plain",leaf,m.varied(colour("52612a")))
                m.face("plain",list(reversed(leaf)),colour("677339"))
                m.rod(leaf[0],leaf[2],.004,colour("975949"),"plain",4,.001,caps=False)


def cart(m):
    """Empty handcart, handles point towards the road at -X."""
    m.rod((0,-.846,.497),(0,.846,.497),.054,IRON,"metal",9)
    m.box("boards",0,0,.578,1.719,1.123,.082,ASH)
    for side in (-1,1):
        wheel(m,0,.711*side,.5,.456)
        m.beam((-1.897,.45*side,.361),(.799,.45*side,.531),.081,.084,OILED,chamfer=.008)
        m.post(.722,.447*side,.002,.569,.081,c=OAK)
        for end in (-1,1):
            m.post(.791*end,.569*side,.585,1.133,.075,c=OILED)
        for k in range(3):
            m.box("wood",0,.552*side,.69+.16*k,1.777,.052,.129,m.varied(DRIFT))
            m.box("wood",.83*side,0,.69+.16*k,.047,1.109,.129,m.varied(OAK))
    wares.sack(m,.298,.243,.621,.784,stitch=hearth.BLUE)
    wares.sack(m,.246,-.228,.621,1.037,stitch=hearth.BLUE)


def shed(barn=False):
    d = Design("barn" if barn else "shed",351 if barn else 217)
    key = "Threshing" if barn else "Salt"
    m = d.mesh(key+"_Shed")
    roof = d.mesh(key+"_Roof",False)
    m.box("stone",0,0,-.358,3.893,5.136,.801,STONE)
    m.box("boards",0,0,.088,3.961,5.189,.098,DRIFT)
    top = 3.481 if barn else 2.995
    for side in (-1,1):
        y = side*2.503
        for x in (-1.88,.0,1.88):
            m.post(x,y,.137,top-.097,.157,c=OILED,chamfer=.008)
            m.box("rock",x,y,.284,.259,.303,.306,STONE,.015)
            m.beam((x,y,top-.955),(x,y-side*.82,top-.193),.098,c=DRIFT)
            if side < 0:
                m.box("wood",x,0,top-.149,.152,5.244,.22,OILED)
        for i in range(19):
            x = (i-9)*.206
            height = top-.247 if barn else 1.301
            m.box("wood",x,y,.127+height/2,.196,.075,height,m.varied(DRIFT if barn else OAK))
        m.box("wood",0,y,top-.194,3.951,.167,.167,OAK)
        m.beam((-1.814,y+.091*side,.329),(1.816,y+.091*side,top-.198),.088,.131,OILED)
        if barn:
            m.prism("siding",[(x,y,top-.032) for x in (-1.922,1.922)]+[(0,y,top+1.559)],(0,-side*.055,0),OAK)
    for i in range(25):
        m.box("wood",1.886,(i-12)*.204,top/2+.065,.071,.199,top-.134,m.varied(OAK))
    for sign in (-1,1):
        m.post(-1.856,sign*1.328,.137,top-.094,.159,c=OAK,chamfer=.007)
        m.beam((-1.856,sign*1.316,top-.948),(-1.856,sign*.626,top-.192),.153,c=OILED)
        if barn:
            m.box("siding",-1.875,sign*1.919,top/2+.033,.077,1.169,top-.185,DRIFT)
    roofs.gable_roof(roof,1.917,2.511,top,.812 if barn else .497,roofs.GRAPHITE if barn else roofs.OLIVE,.334,.413)
    if barn:
        m.place("Handcart",(-.442,0,.144))
        for i in range(5):
            for j in range(3 if i<3 else 2):
                k = i*.574
                m.rod((1.249-k,1.507,.431+j*.537),(1.249-k,2.257,.431+j*.537),.282,HAY,"wood",13)
        with m.frame((.214,-2.262,.141)):
            hearth.rack(m,0,0,0)
        wheel(m,1.058,-1.845,.823,.624)
    else:
        for i in range(4):
            for k in range(1+i%3):
                crate(m,-1.304+i*.778,1.84,.137+k*.439)
        m.place("Barrel",(.969,-1.91,.137))
        m.place("Barrel",(.44,-1.696,.137))
        pail(m,-.153,-1.576,.137)
        table_z = hearth.table(m,-.711,-1.86,.137,1.592,.718)
        wares.basket(m,-.721,-1.91,table_z)
    return d
