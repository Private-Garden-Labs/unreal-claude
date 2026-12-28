"""Masonry, joinery and fitted openings in wall coordinates. The outer wall is v=0."""
from math import ceil, sin, cos, tau, pi
from random import Random
from Hamlet import patina
from Hamlet.joinery import (OAK, OILED, SMOKED, DRIFT, ASH, HAY, STONE, MOSS, LIME, PINE, RUST,
                            INDIGO, IRON, BRASS, INK, PARCHMENT, RED, CREAM, GLAZE, WHITE, add,
                            sub, mul, cross, unit, length, tint, colour)

FLOOR = .32
SILL = 1.035
HEAD = 2.455
WIDE = 1.16
JAMB = .84
OPENING = 2.55
DEPTH = .275
SHUTTERS = {"Green":PINE, "Oxide":RUST, "Blue":INDIGO, "Umber":OILED, "Bare":DRIFT}


def casement(m, style):
    """1.16 by 1.42 m paired casements. Origin at the sill, on the outside face."""
    half = WIDE*.5
    h = HEAD-SILL
    paint = ASH if style != "Umber" else OAK
    for i in (-1,1):
        m.post(i*(half-.041),-.079,0,h,.083,.162,OILED)
        m.post(i*(half-.082),.012,.025,h-.025,.054,.047,paint,chamfer=.004)
        m.box("wood",0,-.076,.042 if i<0 else h-.042,WIDE,.165,.084,OILED)
        m.box("wood",0,.012,.075 if i<0 else h-.075,WIDE-.11,.048,.052,paint)
    m.post(0,-.041,.083,h-.083,.064,.136,paint,chamfer=.004)
    for i in (-1,1):
        m.post(i*.268,-.035,.068,h-.068,.025,.052,paint)
    for k in (1,2):
        m.box("wood",0,-.034,.077+(h-.154)*k/3,WIDE-.13,.052,.034,paint)
    m.box("rock",0,-.035,-.054,1.44,.58,.108,STONE,.012)
    m.box("wood",0,.026,h+.083,1.48,.183,.16,DRIFT,.014)
    m.box("wood",0,.095,h+.159,1.55,.252,.047,OILED,.005)
    m.box("metal",.016,.031,h*.45,.09,.028,.034,BRASS)
    if style == "Bare":
        return
    colour = SHUTTERS[style]
    for side in (-1,1):
        # Open leaves at slightly different angles, each hinged at the reveal.
        angle = m.rng.uniform(3.,13.)
        with m.frame((side*(half+.014),.049,.025),angle*side):
            for j in range(4):
                width = .134
                m.box("wood",side*(.067+.136*j),0,h*.48,width,.042,h-.061,m.varied(colour,.10),.004)
            for x in (.035,.503):
                m.box("wood",side*x,.028,h*.48,.071,.032,h-.06,tint(colour,.78))
            for z in (.058,.659,h-.117):
                m.box("wood",side*.27,.028,z,.407,.031,.083,colour)
            for z in (.197,h-.261):
                m.rod((0,.036,z-.082),(0,.036,z+.082),.017,IRON,"metal",7)
                m.box("metal",side*.136,.05,z,.315,.014,.032,IRON)
                for x in (.054,.239):
                    m.rod((side*x,.049,z),(side*x,.068,z),.012,BRASS,"metal",7)
            # Louvers in the upper leaf, boarded lower leaf.
            if style != "Umber":
                for j in range(7):
                    m.box("wood",side*.267,.039,.726+j*.077,.393,.042,.043,m.varied(colour,.13))


def entrance(m, paint):
    """Fixed-open braced plank door, hung just inside the right jamb."""
    h = OPENING
    for sign in (-1,1):
        m.post(sign*(JAMB-.04),-.105,0,h,.089,.37,OILED,chamfer=.012)
        m.post(sign*(JAMB+.06),.039,0,h+.08,.113,.124,OAK,chamfer=.007)
        m.box("rock",sign*(JAMB+.059),.04,.105,.174,.198,.21,STONE,.015)
    m.box("wood",0,-.088,h-.043,JAMB*2,.362,.09,OAK,.01)
    m.box("wood",0,.05,h+.085,2.1,.207,.185,OILED,.012)
    m.box("wood",0,.17,h+.167,2.19,.342,.059,OAK,.008)
    m.box("rock",0,-.106,.013,1.51,.391,.026,STONE)
    # Leaf normal is +V after the quarter turn. The open face looks into the doorway.
    with m.frame((.77,-.245,.02),90.):
        for j in range(8):
            m.box("wood",-(j+.5)*.186,0,1.198,.183,.064,2.396,m.varied(paint),.004)
        for z in (.22,1.12,2.196):
            m.box("wood",-.746,.05,z,1.467,.061,.125,OAK,.005)
        for a,b in ((.285,1.054),(1.185,2.131)):
            m.beam((-.101,.052,a),(-1.401,.052,b),.047,.098,OAK)
        for z in (.37,2.034):
            m.box("metal",-.41,.049,z,.842,.027,.057,IRON)
            m.rod((-.025,.048,z-.085),(-.025,.048,z+.085),.025,IRON,"metal",8)
            for x in (.121,.39,.697):
                m.rod((-x,.061,z),(-x,.075,z),.018,BRASS,"metal",7)
        m.box("metal",-1.336,.059,.964,.079,.081,.186,IRON)
        m.rod((-1.336,.069,.98),(-1.336,.144,.98),.029,BRASS,"metal",9)
        m.rod((-1.336,.13,.98),(-1.145,.13,.98),.018,BRASS,"metal",8)


def hardware(kit):
    for style in SHUTTERS:
        piece=kit.mesh("Casement_"+style)
        casement(piece,style)
        patina.timber(piece)
    for name,tone in (("Door_Oak",OILED),("Door_Pine",PINE)):
        piece=kit.mesh(name)
        entrance(piece,tone)
        patina.timber(piece)


def glass(m, origin, yaw, width=WIDE, height=HEAD-SILL):
    w = width/2-.078
    with m.frame(origin,yaw):
        m.face("glass",[(-w,-.048,.053),(-w,-.048,height-.053),
                        (w,-.048,height-.053),(w,-.048,.053)],(.028,.046,.048))


def dressed_block(m,ring,depth,col,wear):
    """Strike the exposed arrises back from an uneven bed and split the face."""
    depth_at=m.rng.uniform(-.006,.006)
    bevel=m.rng.uniform(.007,.021)
    center=tuple(sum(p[i] for p in ring)/len(ring) for i in (0,1))
    back=[(x,-.011,z) for x,z in ring]
    lip=[(x,depth-bevel+m.rng.uniform(-.003,.003),z) for x,z in ring]
    scale=m.rng.uniform(.846,.949)
    front=[(center[0]+(x-center[0])*scale,depth+depth_at+m.rng.uniform(-.005,.005),
            center[1]+(z-center[1])*scale) for x,z in ring]
    mid=(center[0],depth+depth_at+m.rng.uniform(.002,.015),center[1])

    def face(points,light):
        m.face("gneiss",points,tint(col,light))
        # One surface can span the damp line. Interpolate shelter continuously.
        buf=m.sections["gneiss"].colours
        for k,(x,y,z) in enumerate(points):
            buf[k-len(points)]=(*buf[k-len(points)],1.-wear(x,z))

    # The backs are hidden in a solid mortar wall which supplies collision.
    for i in range(-1,len(ring)-1):
        j=i+1
        face([back[i],lip[i],lip[j],back[j]],.672)
        face([lip[i],front[i],front[j],lip[j]],m.rng.uniform(.77,.954))
        face([mid,front[j],front[i]],m.rng.uniform(.943,1.05))


def rough_stones(m, lo, hi, bottom, top, rows=3, width=.42, wall=False, wear=None):
    """Chipped fieldstone with continuous, gently varying mortar courses."""
    rng = m.rng
    if hi-lo<.052:
        return
    m.box("rock",(lo+hi)*.5,.008,(bottom+top)*.5,hi-lo,.029,top-bottom,(.332,.323,.269))
    palette=((.435,.377,.302),(.422,.39,.348),(.311,.331,.325),(.372,.373,.338),
             (.536,.514,.435),(.345,.296,.214),(.492,.449,.383),(.307,.315,.274))
    h=(top-bottom)/rows

    def bed(x,row):
        if row==0 or row==rows:
            return bottom+h*row
        return bottom+h*(row+.104*sin(x*2.347+row*2.078)+.053*sin(6.41*x-1.11*row))

    wear=wear or (lambda x,z:patina.exposure(x,z,(),max(abs(lo),abs(hi))))
    for row in range(rows):
        a=lo
        while hi-a>.052:
            b=min(hi,a+rng.uniform(.568,1.503)*width)
            if hi-b<width*.435:
                b=hi
            x0,x1=a+.004,b-.004
            deep=rng.uniform(.047,.075) if wall else rng.uniform(.066,.103)
            def corner(x,r,sign):
                z=bed(x,r)+(.005 if r==row else -.005)
                cx=min((x1-x0)*.26,rng.uniform(.015,.083))
                cz=min(h*.187,rng.uniform(.014,.073))
                return (x+cx*sign,z),(x,z+(cz if r==row else -cz))

            p,q=corner(x0,row,1)
            r,s=corner(x1,row,-1)
            t,u=corner(x1,row+1,-1)
            v,w=corner(x0,row+1,1)
            ring=[p,r,s,u,t,v,w,q]
            col=m.varied(rng.choice(palette),.147)
            if wall:
                col=tint(col,1.121)
            dressed_block(m,ring,deep,col,wear)
            a=b


def outside(m,a,b,z0,z1,shade,wear):
    """A continuous trowelled finish with stains beneath each flashing."""
    nx,nz=ceil((b-a)/.19),ceil((z1-z0)/.248)
    xs=[a+(b-a)*i/nx for i in range(nx+1)]
    zs=[z0+(z1-z0)*i/nz for i in range(nz+1)]
    table=[[1.-wear(x,z) for z in zs] for x in xs]
    for i,(l,r) in enumerate(zip(xs,xs[1:])):
        for j,(d,h) in enumerate(zip(zs,zs[1:])):
            m.face("lime",[(l,0,d),(l,0,h),(r,0,h),(r,0,d)],shade)
            m.sections["lime"].colours[-4:]=[
                (*shade,table[x][z]) for x,z in ((i,j),(i,j+1),(i+1,j+1),(i+1,j))]


def wall(m, pane, center, yaw, length, top, openings, style, skin, tone, *,
         front=False, upper=False, timbered=False, siding=False):
    """Openings are u coordinates. Wall sections meet reveals without hidden wall faces."""
    half = length/2
    with m.frame(center,yaw):
        apertures = [(x-WIDE/2,x+WIDE/2,SILL,HEAD) for x in openings]
        if front:
            apertures.append((-JAMB,JAMB,FLOOR,FLOOR+OPENING))
            m.place("Door_Pine" if style in ("Green","Blue") else "Door_Oak",(0,0,FLOOR))
            m.place("Lantern",(1.14,.051,2.296))
        if upper:
            apertures.extend((x-WIDE/2,x+WIDE/2,SILL+3.095,HEAD+3.095) for x in openings)
        for low,high,bottom,head in apertures:
            if bottom == FLOOR:
                continue
            anchor = ((low+high)/2,0,bottom)
            m.place("Casement_"+(style if front or bottom == SILL else "Bare"),anchor)
            glass(pane,m.at(anchor),m.yaw)
        cut = sorted(set([-half,half] + [edge for a,b,z,h in apertures for edge in (a,b)]))
        if cut[0] < -half or cut[-1] > half:
            raise ValueError(f"Opening outside {length} m wall")
        band = .82
        def wear(x,z):
            return patina.exposure(x,z,openings,half,upper)
        def segment(a,b,z0,z1):
            if z1-z0 < .005:
                return
            if z0 < band:
                c = min(z1,band)
                m.box("stone",(a+b)*.5,-DEPTH*.5,(c+z0)*.5,b-a,DEPTH,c-z0,STONE)
                z0 = c
            if z1-z0 < .005:
                return
            # A dark boarded loft over the older load-bearing stonework.
            if upper and z1>3.41:
                low = max(z0,3.41)
                m.box("siding",(a+b)*.5,-DEPTH*.5,(z1+low)*.5,b-a,DEPTH,z1-low,DRIFT)
                if z0>=3.41:
                    return
                z1=3.41
            layer=.006 if skin=="lime" else 0.
            m.box(skin,(a+b)*.5,-(DEPTH+layer)*.5,(z1+z0)*.5,b-a,DEPTH-layer,z1-z0,tone)
            if layer:
                outside(m,a,b,z0,z1,tone,wear)
            # A pale internal wash behind the timber cladding or masonry.
            if skin in ("siding","stone"):
                m.box("lime",(a+b)*.5,-DEPTH-.005,(z1+z0)*.5,b-a,.011,z1-z0,LIME)
            if siding:
                for i in range(ceil(a/.217),ceil(b/.217)):
                    x = i*.217
                    if a+.012 < x < b-.012:
                        m.post(x,.011,z0,min(z1,top-.10),.039,.038,m.varied(OILED))
        for a,b in zip(cut,cut[1:]):
            z = FLOOR
            for low,high,bottom,head in sorted(apertures,key=lambda entry:entry[2]):
                if low <= a and high >= b:
                    segment(a,b,z,bottom)
                    z = head
            segment(a,b,z,top)
        lower = [(-half,-JAMB-.023),(JAMB+.023,half)] if front else [(-half,half)]
        for a,b in lower:
            rough_stones(m,a,b,-.118,.781,4,wear=wear)
            m.box("rock",(a+b)*.5,.012,.797,b-a,.218,.088,STONE,.008)
        if skin=="stone":
            # Lay through-courses with stopped ends at each opening.
            highest = 3.371 if upper else top-.25
            runs = [(.836,SILL,1),(SILL,HEAD,5),(HEAD,FLOOR+OPENING,2),
                    (FLOOR+OPENING,highest,2 if upper else 1)]
            for low,high,rows in runs:
                if high-low<.09:
                    continue
                start = -half
                for a,b,z0,z1 in sorted(apertures):
                    if z0<high and z1>low:
                        rough_stones(m,start,a,low,high,rows,.562,True,wear)
                        start=b
                rough_stones(m,start,half,low,high,rows,.562,True,wear)
        # Drop the top plate under the projecting rafter feet on both axes.
        plate = top-.20
        for edge in (-1,1):
            m.post(edge*(half-.069),.039,.829,plate,.157,.148,OILED,chamfer=.012)
        belts = [plate-.086] + ([3.41] if upper else [])
        for z in belts:
            m.box("wood",0,.049,z,length+.104,.158,.178,OILED,.012)
        if timbered:
            # Frame only the blind fields between the shutters.
            for a,b in zip(cut,cut[1:]):
                if b-a < 1.08 or any(a >= low and b <= high for low,high,_,_ in apertures):
                    continue
                x = (a+b)*.5
                m.post(x,.039,.837,plate-.154,.115,.132,OAK,chamfer=.006)
                for t in belts:
                    for side in (-1,1):
                        m.beam((x,.049,t-.729),(x+side*min(.59,(b-a)*.31),.049,t-.079),.117,.10,OAK)


def gable_end(m, span, top, pitch, tone, blind=False, hay=False):
    """Boarded or limewashed infill and an articulated king-post truss."""
    high = top+span*pitch
    m.prism("siding" if blind else "lime",
            [(-span,0,top),(span,0,top),(0,0,high)],(0,-.226,0),tone)
    m.box("wood",0,.059,top-.079,span*2-.113,.185,.217,OILED,.012)
    for sign in (-1,1):
        m.beam((0,.059,high-.09),(sign*span,.059,top-.078),.157,.159,OILED,chamfer=.008)
        m.beam((sign*.115,.035,top+.018),(sign*span*.515,.035,top+span*pitch*.47),.119,.123,DRIFT)
        m.post(sign*span*.59,.033,top,top+span*pitch*.4,.116,.107,OAK)
    if not blind:
        m.post(0,.028,top,high,.15,.126,OILED)
    if hay:
        m.box("wood",0,.113,top+1.092,1.67,.074,1.892,SMOKED)
        for side in (-1,1):
            for j in range(5):
                m.box("wood",side*(j+.5)*.158,.17,top+1.097,.154,.064,1.84,m.varied(DRIFT))
            for h in (.402,1.77):
                m.box("wood",side*.4,.206,top+h,.76,.048,.09,OAK)
            m.beam((side*.72,.206,top+.45),(side*.071,.206,top+1.729),.051,.083,OAK)
        m.box("wood",0,.101,top+2.128,1.91,.222,.187,OILED)
    else:
        z = top+min(span*pitch*.435,1.14)
        m.box("plain",0,.11,z,.785,.066,.949,INK)
        for i in range(8):
            m.box("wood",0,.155,z-.367+i*.106,.683,.084,.066,m.varied(DRIFT))
        for side in (-1,1):
            m.box("wood",side*.4,.15,z,.083,.13,1.047,OILED)
            m.box("wood",0,.158,z+.469*side,.928,.143,.09,OAK)


def soil(m,depth,landing):
    """Loose silt and fragments of heel and toe on a well-used threshold."""
    salt={"farm":1151,"mill":668,"keeper":2715,"upland":463}.get(m.design.kind)
    if salt is None:
        return
    rng=Random(salt)
    offset=rng.uniform(-.305,.247)
    # The second and third prints lose soil on the drier planks.
    left=1 if salt%2 else -1
    for step in range(3 if depth>1. else 2):
        x=offset+left*.112
        y=depth+(.231,-.227,-.749)[step]
        z=(.16 if step==0 else landing)+.0017
        a=rng.uniform(-.091,.091)+left*.127
        tinting=(.351,.252,.146) if step==0 else (.269,.187,.113)
        def point(u,v):
            return x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z
        for k,r in enumerate((.018,.039,.045,.048,.045,.043,.033,.021,.014,0.,.031,.034,.032,.024)):
            if not r:
                continue
            v=-.133+.019*k
            r*=rng.uniform(.874,1.095)
            mid=left*.006*sin(k*.65)
            lo,hi=mid-r,mid+r
            for sign in (-1,1):
                if rng.random()<.111+step*.126:
                    continue
                edge=lo if sign<0 else mid+rng.uniform(-.002,.008)
                far=hi if sign>0 else mid-rng.uniform(.003,.012)
                if far-edge<.004:
                    continue
                d=rng.uniform(.011,.019)
                face=[point(edge,v),point(far,v),point(far-.001,v+d),point(edge+.002,v+d)]
                m.face("rock",face,tint(tinting,rng.uniform(.812,1.201)+step*.173))
            if rng.random()<.543:
                u=mid+(r+rng.uniform(.006,.042))*rng.choice((-1,1))
                d=rng.uniform(.003,.012)
                m.face("rock",[point(u,v),point(u+d,v),point(u+d*.37,v+d*.816)],tinting)
        left=-left


def deck(m,width,depth,covered=False,rail=True,landing=FLOOR):
    """Deck measured out from the wall. The center always has a 1.9 m approach."""
    half = width*.5
    m.box("stone",0,depth*.5,.087,width,depth,.302,STONE)
    count = max(3,round(depth/.17))
    for k in range(count):
        m.box("boards",0,depth*(k+.5)/count,landing-.041,width+.037,depth/count-.003,.082,m.varied(ASH),.003)
    m.box("wood",0,depth+.019,landing-.076,width+.068,.068,.168,OILED,.008)
    m.box("stone",0,depth+.255,-.026,2.06,.511,.346,STONE)
    m.box("rock",0,depth+.254,.124,2.108,.532,.072,ASH,.014)
    soil(m,depth,landing)
    for sign in (-1,1):
        if covered:
            x = sign*(half-.133)
            m.post(x,depth-.132,landing,2.787,.146,.146,OAK,chamfer=.012)
            m.box("rock",x,depth-.132,landing+.124,.248,.239,.248,STONE,.014)
            for z in (landing+.273,2.524):
                m.box("wood",x,depth-.132,z,.205,.211,.085,OILED,.007)
            m.beam((x,depth-.132,2.046),(x-sign*.62,depth-.132,2.682),.109,.12,OAK)
            m.beam((x,depth-.132,2.046),(x,depth-.79,2.73),.1,.116,OAK)
        if rail and half>1.91:
            x = half-.138
            m.post(sign*1.16,depth-.128,landing,1.24,.098,c=OAK,chamfer=.008)
            for h in (.528,1.182):
                m.box("wood",sign*(x+1.16)/2,depth-.128,h,x-1.,.092,.078,OILED,.005)
            bars = max(2,round((x-1.16)/.19))
            for k in range(1,bars):
                m.post(sign*(1.16+(x-1.16)*k/bars),depth-.128,.521,1.17,.045,c=DRIFT)
