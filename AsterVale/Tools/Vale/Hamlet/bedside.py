"""An owner's keepsakes above a Weirfold bed.

Local origin is the bed centre on its floor, with +X toward the pillow.
Both timber posts support a 20 cm deep ledge. Nothing projects into the
aisle, into the sleeper's head volume or below the existing pillow line.
"""
from math import cos,sin,pi,tau
from Hamlet import loom,supper
from Hamlet.handwork import cord
from Hamlet.joinery import (OILED,OAK,ASH,DRIFT,IRON,BRASS,CREAM,RED,PARCHMENT,INK,
                            X,Y,colour,add,tint)

GOLD=colour("cfaa67")
CLAY=colour("9f412a")
NIGHT=colour("304a55")
TEAL=colour("174f46")
LEATHER=colour("6e3523")
PAPER=colour("d7c6a9")
WAX=colour("85251e")
IVORY=colour("ede5cb")
TOP=1.114


def ledge(m,key):
    """Pinned to the head posts. The faint strip of end grain catches window light."""
    finish={"Farm":OAK,"Cottage":OILED,"Keeper":DRIFT}[key]
    m.box("wood",1.059,0.,TOP-.018,.219,1.278,.036,finish,.0046)
    m.box("wood",1.162,0.,TOP+.021,.019,1.262,.055,finish,.003)
    for s in (-1.,1.):
        y=s*.559
        m.rod((1.035,y,TOP-.046),(1.035,y,TOP+.002),.011,OILED,"wood",8)
        m.box("metal",.97,y,TOP-.032,.021,.027,.059,IRON,.002)
        for z in (TOP-.019,TOP-.046):
            m.rod((.957,y,z),(.964,y,z),.0058,BRASS,"metal",7,.0069)
    # A narrow inset on the front edge, worn smooth near the nearest post.
    a,b,c={"Farm":(CLAY,IVORY,TEAL),"Cottage":(BRASS,LEATHER,OILED),"Keeper":(NIGHT,IVORY,TEAL)}[key]
    m.box("plain",.9486,-.012,TOP-.016,.0024,1.173,.009,a)
    for j in range(10):
        y=(j-4.5)*.098
        n=1 if key=="Cottage" else 3
        for line in range(n):
            m.box("plain",.947,y+.006*(line-1),TOP-.016,.002,.003,.011,c if line==1 else b)


def dolly(m):
    """Unthreshed straw drawn up in a fan and knotted above the last ears."""
    rng=m.rng
    for i in range(19):
        a=i*tau/19.
        r=.051+.01*sin(4.21*i)
        foot=(r*cos(a),r*sin(a),rng.random()*.011)
        waist=(.018*cos(a),.018*sin(a),.105)
        head=(.013*cos(a),.013*sin(a),.177)
        fibre=m.varied(GOLD,.263)
        m.rod(foot,waist,.0072,fibre,"cloth",5,.0044)
        m.rod(waist,head,.0044,fibre,"cloth",5,.0031,caps=False)
        if i%2==0:
            tip=(.024*cos(a+.63),.024*sin(a+.63),.227+.006*sin(i))
            m.rod(head,tip,.004,m.varied(GOLD,.12),"cloth",4,.001)
    m.turned(0.,0.,0.,[(.001,.041),(.093,.016),(.113,.023),(.13,.027),(.153,.014),
                        (.165,.022),(.182,.026),(.203,.018),(.208,.006)],GOLD,"cloth",12)
    for s in (-1.,1.):
        for i in range(5):
            arm=(.003*i,s*.081,.147+.004*i)
            m.rod((.001,0.,.132),arm,.0047,m.varied(GOLD,.24),"cloth",5,.0032)
        m.rod((.006,s*.053,.145),(.006,s*.065,.149),.013,RED,"cloth",8)
    for h,c,r in ((.046,IVORY,.043),(.049,CLAY,.042),(.095,CLAY,.026),
                  (.101,IVORY,.025),(.147,RED,.021),(.192,TEAL,.026)):
        m.rod((0.,0.,h),(0.,0.,h+.0055),r,c,"cloth",10,r*.96)
    # A visibly twisted halo, plaited into both outstretched arms.
    for i in range(2):
        pts=[]
        for j in range(27):
            a=pi*j/26.
            pts.append((.012+.004*cos(31.*a+pi*i),.08*cos(a),.151+.102*sin(a)))
        cord(m,pts,.0048,GOLD if i else CREAM,reference=X,sides=4)


def farmer(m):
    with m.frame((1.058,-.428,TOP),-27.):
        dolly(m)
    with m.frame((1.024,-.002,TOP+.043),84.):
        loom.shuttle(m)
    loom.wool(m,(1.043,.394,TOP+.084),CLAY,.924)
    with m.frame((1.043,.394,TOP)):
        supper.pot(m,[(0.,.051),(.009,.058),(.024,.068),(.036,.086),
                      (.037,.081),(.017,.046)],[NIGHT,IVORY,NIGHT,IVORY,NIGHT],15)
    for s in (-1.,1.):
        a=(1.03+.018*s,.395-.048*s,TOP+.056)
        b=(1.084-.028*s,.40+.094*s,TOP+.249+s*.036)
        m.rod(a,b,.0045,ASH,n=7,r2=.0052)
        m.rod(b,add(b,(0.,0.,.012)),.011,ASH,n=8,r2=.006)
    line=[(.98,.367,TOP+.095),(.97,.311,TOP+.036),(.955,.303,TOP+.004),
          (.94,.311,TOP-.008),(.939,.336,TOP-.092),(.941,.363,TOP-.111),
          (.943,.384,TOP-.082),(.942,.399,TOP-.017),(.967,.421,TOP+.036),(1.,.452,TOP+.071)]
    cord(m,line,.0031,CLAY,reference=X,sides=5)


def spectacles(m):
    """Folding brass readers. Open wire rims preserve the weave behind them."""
    for side in (-1.,1.):
        x=.037*side
        ring=[(x+.032*cos(a),-.006*cos(a*2.)-.011*sin(a),.031+.029*sin(a))
              for a in (i*tau/24 for i in range(24))]
        cord(m,ring,.00265,BRASS,reference=Y,sides=5,loop=True,mat="metal")
        m.rod((x*1.72,-.006,.032),(x*1.96,-.006,.032),.0042,IRON,"metal",8)
        bow=[(side*.069,-.006,.031),(side*.071,-.021,.034),(side*.069,-.097,.029),
             (side*.064,-.127,.022),(side*.06,-.136,.008),(side*.056,-.135,.002)]
        cord(m,bow,.00275,tint(BRASS,.78),reference=X,sides=5,mat="metal")
    cord(m,[(-.014,-.011,.052),(-.009,-.008,.056),(0.,-.006,.059),
            (.009,-.008,.056),(.014,-.011,.052)],.0024,BRASS,reference=Y,sides=5,mat="metal")


def letter(m):
    """Propped folded folio. A split line of ink ends above a cracked seal."""
    def leaf(x,z): return (x,-.21*z,z)
    for a,b in ((-.132,-.023),(-.023,.136)):
        m.prism("plain",[leaf(a,0.),leaf(b,0.),leaf(b,.192),leaf(a,.192)],(0.,-.004,0.),PAPER)
    for k in range(4):
        p=(0.,-.003,.047*k+.007)
        m.rod(add(p,(-.133,-p[2]*.21,.002)),add(p,(.13,-p[2]*.21,.002)),.0014,CREAM,"plain",4)
    for j in range(8):
        z=.165-.014*j
        x=-.108+.006*(j%3)
        for _ in range(m.rng.randrange(4,7)):
            end=min(.099,x+m.rng.uniform(.012,.036))
            if x>=end: break
            def pen(u,h):
                a=z+h
                return u,.0017-.21*a,a
            pts=[pen(x+(end-x)*i/6.,.0016*sin(i*1.9+j)+.0014*i/6.) for i in range(7)]
            cord(m,pts,.00093,tint(INK,2.4),reference=Y,sides=4,mat="plain")
            x=end+.009
    for side in (-1.,1.):
        a=(side*.098,.032,.006)
        m.beam(a,(side*.098,-.034,.129),.009,.013,OAK,chamfer=.002)
    m.rod((.071,-.013,.044),(.071,.002,.044),.021,WAX,"plain",11,.018)
    m.rod((.071,.002,.044),(.071,.004,.044),.013,tint(WAX,1.4),"plain",9)
    for d in (-1.,1.):
        m.rod((.063,.004,.044+d*.008),(.079,.004,.044-d*.008),.00169,tint(WAX,.51),"plain",4)


def miller(m):
    # A bound account book and reading glass nearest the open side.
    with m.frame((1.055,.279,TOP),85.):
        m.box("plain",0,0,.03,.254,.166,.045,PARCHMENT,.003)
        for z in (.004,.054):
            m.box("plain",0,0,z,.267,.182,.008,LEATHER,.003)
        m.box("plain",0,-.088,.03,.268,.015,.059,LEATHER,.007)
        for z in (.016,.023,.043):
            m.box("plain",0,.083,z,.251,.002,.0016,tint(PAPER,.73))
        with m.frame((-.008,.068,.058),-3.):
            spectacles(m)
    with m.frame((1.008,-.019,TOP),92.):
        letter(m)
    # A small wooden flour measure. Its lip and handle are worn pale.
    x,y=1.053,-.42
    with m.frame((x,y,TOP)):
        supper.pot(m,[(0.,.052),(.017,.058),(.105,.066),(.114,.071),
                      (.117,.063),(.104,.059),(.021,.05)],[OAK,OAK,ASH,ASH,OAK,OILED],14,"wood")
    for h,r in ((.017,.06),(.098,.0675)):
        m.rod((x,y,TOP+h),(x,y,TOP+h+.01),r,IRON,"metal",14,caps=False)
    m.beam((x,y+.05,TOP+.094),(x-.018,y+.176,TOP+.111),.023,.031,ASH,chamfer=.005)


def carving(m):
    """Painted duck in a single piece of alder, head turned to the room."""
    chest=colour("864635")
    water=colour("344f53")
    wings=colour("827961")
    m.turned(0.,0.,0.,[(0.,.043),(.008,.045),(.012,.038)],OILED,"wood",14)
    rings=[(-.166,.006,.003,.084),(-.122,.027,.012,.069),(-.091,.044,.026,.052),
           (-.048,.053,.036,.047),(.017,.061,.041,.05),(.06,.054,.04,.055),
           (.092,.038,.033,.062),(.113,.009,.009,.072)]
    for i,(before,after) in enumerate(zip(rings,rings[1:])):
        def p(row,j):
            y,w,d,z=row
            a=tau*j/14.
            return cos(a)*w,y,z+sin(a)*d
        for j in range(14):
            c=chest if i>=4 else wings if i>=2 else water
            if j in (0,6,7,13) and i in (1,2,3): c=NIGHT
            if j in (1,5) and i in (1,2,3): c=IVORY
            m.face("plain",[p(before,j),p(after,j),p(after,j+1),p(before,j+1)],m.varied(c,.14))
    for ix in (0,-1):
        m.rod((0.,rings[ix][0]-.003,rings[ix][3]),(0.,rings[ix][0]+.003,rings[ix][3]),
              .007 if not ix else .012,chest if ix else water,"plain",7)
    with m.frame((0.,.071,.076),28.):
        m.turned(0.,0.,0.,[(-.013,.022),(.022,.031),(.047,.034),(.068,.025),(.077,.006)],
                 TEAL,"plain",12,smooth=False)
        m.rod((0.,0.,.011),(0.,0.,.017),.032,IVORY,"plain",12)
        for side in (-1.,1.):
            m.rod((side*.027,.013,.043),(side*.033,.013,.043),.006,GOLD,"plain",9)
            m.rod((side*.033,.013,.043),(side*.034,.013,.043),.004,INK,"plain",8)
        m.beam((0.,.022,.032),(0.,.081,.026),.029,.013,GOLD,"plain",.004)
        m.box("plain",0.,.077,.026,.022,.011,.011,NIGHT,.003)
    for side in (-1.,1.):
        for i in range(4):
            y=.001-.016*i
            m.rod((side*(.06-.003*i),y,.055),(side*(.05-.004*i),y-.029,.068),
                  .006,CREAM if i==0 else water,"plain",5,.002)


def keeper(m):
    with m.frame((1.044,-.352,TOP),-93.):
        supper.pitcher(m,NIGHT)
    with m.frame((1.053,.168,TOP+.009),17.):
        carving(m)
    m.box("cloth",1.048,.152,TOP+.004,.173,.361,.009,TEAL,.003)
    for end in (-1.,1.):
        for k in range(2):
            m.box("cloth",1.048,.152+end*(.147+k*.014),TOP+.009,.174,.006,.002,IVORY)


def install(m,key):
    tasks={"Farm":farmer,"Cottage":miller,"Keeper":keeper}
    if key not in tasks: return
    with m.detail(7908+221*tuple(tasks).index(key)):
        ledge(m,key)
        tasks[key](m)
