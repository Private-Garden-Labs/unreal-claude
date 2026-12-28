"""Exposed beds, reveals, coping and bridge spandrels in local quarry stone.

Axes are metres, X across a facade and +Y outward. Beds can follow a sloping
parapet or pass through an arch opening. A recessed core gives a continuous
collision surface. The irregular faces share the residential quarry shader.
"""
from math import cos, sin, sqrt, pi, ceil
from Hamlet import frames, patina
from Hamlet.joinery import (ASH, DRIFT, OAK, OILED, IRON, BRASS, MOSS, STONE, colour,
                            add, sub, mul, cross, unit, mix, tint)
from Hamlet.drystone import fieldstone


QUARRY=((.486,.472,.429),(.385,.409,.436),(.595,.544,.455),(.409,.393,.361),
        (.326,.359,.364),(.519,.511,.44),(.562,.529,.481),(.433,.444,.415))
DUST=(.213,.207,.19)
CINDER=(.273,.329,.328)
LIME=(.581,.542,.462)


def clamp(x):
    return min(1.,max(0.,x))


def spandrels(m,x,y,h,r,wall,depth,segments=12):
    """Recessed packing between circular voussoirs and stepped masonry beds.

    Half the fan terminates against the jamb, half under the course above
    the crown. The two sides share a joint at the key. Each chord lies
    inside the outer ring but stays outside the clear passage.
    """
    if min(r,wall,depth)<=0 or segments<4 or segments%2:
        raise ValueError("Provide a vault and an even number of radial beds per side")
    core=r+wall*.74
    outer=r+wall*1.35
    if core*cos(pi/(4*segments))<=r:
        raise ValueError("Increase sector density for this thin arch")
    for side in (-1,1):
        def radial(j):
            angle=pi*j/(2*segments)
            a,b=cos(angle),sin(angle)
            return [(x+side*k*a,y-depth*.5,h+k*b) for k in (core,outer/max(a,b))]
        for i in range(segments):
            p,q=radial(i)
            v,w=radial(i+1)
            m.prism("gneiss",[p,q,w,v],(0,depth,0),tint(QUARRY[(i*3+side)%len(QUARRY)],.77))


def wet(x,z,seed=0.,height=.49,damage=.0):
    """Splash line and concentrated streaks below exposed wall heads."""
    stain=.68*clamp((height+.091*sin(4.5*x+seed)+.12*cos(x*2.6+seed)-z)*1.12)
    streak=clamp(.17+.37*sin(2.26*x+.21*z+seed)*cos(.6-z*.72)+.285*sin(7.12*x+seed))
    return clamp(stain+damage*.381+streak*(.237+damage*.2))


def chip(m,ring,depth,col,wear):
    # Break the texture phase and the dip of a vein at each joint. Each
    # stone's fracture planes keep the same regional colour and relief.
    section=m.sections["gneiss"]
    mark=len(section.uv)
    frames.dressed_block(m,ring,depth,col,wear)
    s=m.rng.uniform(.64,1.82)
    theta=m.rng.uniform(-.347,.347)
    a,b=s*cos(theta),s*sin(theta)
    u,v=m.rng.uniform(-1.7,1.7),m.rng.uniform(-1.7,1.7)
    for i in range(mark,len(section.uv)):
        x,z=section.uv[i]
        section.uv[i]=(u+a*x-b*z,v+b*x+a*z)


def rubble(m,lo,hi,bed,crown,*,width=.472,depth=.075,age=.0,light=1.,ashlar=False,seed=0.,sill=.55):
    """One staggered course in front of an existing solid wall."""
    rng=m.rng
    x=lo
    while hi-x>.073:
        y=min(hi,x+width*rng.uniform(.546 if not ashlar else .769,1.47 if not ashlar else 1.218))
        if hi-y<.305*width:
            y=hi
        h=min(crown(x)-bed(x),crown(y)-bed(y))
        if h<.072:
            x=y
            continue
        def corner(u,r,f):
            direction=1. if r==0 else -1.
            line=bed if r==0 else crown
            k=min(.19*h,rng.uniform(.015,.092))*(.61 if ashlar else 1.)
            drift=min((y-x)*.199,rng.uniform(.019,.085))*(.6 if ashlar else 1.)
            return (u+f*drift,line(u+f*drift)+direction*.004),(u,line(u)+(k+.004)*direction)
        p,q=corner(x+.003,0,1)
        r,s=corner(y-.003,0,-1)
        t,u=corner(y-.003,1,-1)
        v,w=corner(x+.003,1,1)
        colour=m.varied(rng.choice(QUARRY),.135)
        gain=(1.03 if ashlar else 1.)*light
        if age and rng.random()<age*.34:
            colour=mix(colour,MOSS,rng.uniform(.23,.77))
        chip(m,(p,r,s,u,t,v,w,q),depth*rng.uniform(.83,1.3),tint(colour,gain),
             lambda l,z:wet(l,z,seed,sill,age))
        x=y


def line(x,row,face):
    level=.29*row-.29
    if row in (0,1,2,8,13,14,16,23,26,27):
        return level
    return level+.027*cos(3.43*x+.66*face+1.54*row)+.013*sin(row*1.6+1.87*x-.77*face)


def wall_course(m,lo,hi,row,face,*,ruined=False,top=False):
    """Set back from the edge of the stone, carrying lintels and worn skins."""
    if hi-lo<.08:
        return
    ashlar=row in (1,13,26)
    depth=.483 if ashlar else .421
    centre=1.589
    level=row*.29-.29
    age=.78 if ruined else .17
    # Front and back can be seen through each of the two archways. A bonded
    # rubble core prevents sky being visible in mortar joints after LOD.
    m.box("gneiss",(lo+hi)*.5,centre,level+.145,hi-lo,depth,.296,m.varied(DUST,.09))
    with m.frame((0,centre+.5*depth-.007,0)):
        rubble(m,lo,hi,lambda x:line(x,row,face),lambda x:line(x,row+1,face),
               width=.61 if ashlar else .449,age=age,light=1.225 if ashlar else 1.,
               ashlar=ashlar,seed=face*2.31)
    if row<13 or ruined:
        with m.frame((0,centre-.5*depth+.006,0),180.):
            rubble(m,-hi,-lo,lambda x:line(-x,row,face),lambda x:line(-x,row+1,face),
                   width=.575,depth=.057,age=age,light=.825,seed=face*.91)
    if ruined and top:
        count=max(1,round((hi-lo)/.415))
        d=(hi-lo)/count
        for i in range(count):
            if m.rng.random()<.22:
                continue
            fieldstone(m,lo+(i+.5)*d,centre,level+.237,d*.98,.52,
                       m.rng.uniform(.121,.387),weather=1.,cap=True)


def arch_stones(m,r,h,wall,depth,blocks,ruined=False):
    """Tapered voussoirs around the tower apertures including a projecting key."""
    for i in range(blocks):
        key=i==blocks//2
        radius=r+wall+m.rng.uniform(-.016,.031)+(.086 if key else 0.)
        low,high=pi*(i+.017)/blocks,pi*(i+.983)/blocks
        def p(a,b):
            return cos(a)*b,h+sin(a)*b
        ring=[p(low,r),p(low,radius),p(high,radius),p(high,r)]
        shade=m.varied(mix(CINDER,LIME,.843 if key else .574),.135)
        m.prism("gneiss",[(x,1.314,z) for x,z in ring],(0,depth,0),tint(shade,.838))
        with m.frame((0.,1.31+depth,0.)):
            chip(m,ring,.093 if key else .049,shade,
                 lambda x,z:wet(x,z,1.6,h*.32,.736 if ruined else .18))


def plinth(m,face,portal,ruined):
    """A low battered footing with drained ends at the doorway."""
    for side in (-1,1):
        a,b=(.751,1.96) if portal else (0.,1.96)
        if side<0:
            a,b=-b,-a
        n=2 if portal else 4
        for i in range(n):
            x0,x1=a+(b-a)*i/n,a+(b-a)*(i+1)/n
            with m.frame((0.,1.94,0.)):
                fieldstone(m,(x0+x1)*.5,0.,-.406,x1-x0+.01,.426,
                           m.rng.uniform(.516,.62),cap=True,weather=.853 if ruined else .224)
    if portal and not ruined:
        # Flat worn threshold in two low steps. Leave a full capsule-wide gap.
        for j in range(2):
            for i in range(3):
                m.box("gneiss",(i-1)*.52,2.025+j*.227,.049-.051*j,.523,.296,.107,
                      m.varied(QUARRY[(i+face+j)%len(QUARRY)],.113),.018)


def span(m,half,rim,rise,top):
    """Hog-backed parapets and gently increasing masonry over the haunches.

    The arch runs along Y. Leave the top of the original walk and its outer
    rail intact. The inside skins must stay clear of both lane boundaries.
    """
    base=rise-.65-3.1
    major=half*.83+.42
    def soffit(x):
        return base+3.46*sqrt(max(0.,1.-(x/major)**2))
    def course(t,row):
        thickness=.163
        return top(t)+.008+row*thickness+(.014*sin(3.21*t+row*1.76) if row in (1,2) else 0.)
    # Three crossing stones bond the two faces of each parapet. Outside skins
    # lean over the spandrels. The interior face is 1.5 m from the centreline.
    for side in (-1,1):
        with m.frame((side*rim,0.,0.),-90.*side):
            for row in range(3):
                with m.frame((0.,.003,0.)):
                    rubble(m,-half+.68,half-.68,lambda x:course(x,row),lambda x:course(x,row+1),
                           width=.398+.092*row,depth=.053,age=.197,sill=-1.,seed=side*.49)
                with m.frame((0.,-.319,0.),180.):
                    rubble(m,-half+.775,half-.775,lambda x:course(-x,row),lambda x:course(-x,row+1),
                           width=.351+.057*row,depth=.043,age=.159,sill=-1.,seed=side*1.37)
            # Set split caps over the ashlar. A broad top gives a rare place
            # to sit and look down between the wheel and the plunge.
            lo=-half+.8
            while lo<half-.855:
                hi=min(half-.795,lo+m.rng.uniform(.367,.782))
                if hi>half-1.08:
                    hi=half-.795
                col=m.varied(m.rng.choice(QUARRY),.161)
                m.beam((lo,-.164,top(lo)+.578),(hi-.004,-.164,top(hi)+.578),
                       m.rng.uniform(.437,.486),m.rng.uniform(.102,.133),col,"gneiss",.024)
                lo=hi
            # Build the exposed apron over the extrados in laid courses.
            # Clip both ends to the relieved ring, keeping the keystone clear.
            for direction in (-1,1):
                for row in range(16):
                    y=-.157-.225*row
                    def crown(x):
                        return top(x)+y
                    def bed(x):
                        return max(crown(x)-.226,soffit(x)+.013)
                    a,b=0.,half-.75
                    if crown(b)-bed(b)<.087:
                        break
                    for _ in range(18):
                        k=(a+b)*.5
                        if crown(k)-bed(k)<.081:
                            a=k
                        else:
                            b=k
                    lo,hi=(b,half-.75) if direction>0 else (.75-half,-b)
                    with m.frame((0.,-.007,0.)):
                        rubble(m,lo,hi,bed,crown,width=.499,depth=.079,light=.965,
                               age=.36,sill=-1.24,seed=side*.73)
                # Hooped staples and fixing plates where the stone changes
                # thickness give the parapet a visible assembly sequence.
                x=(half-.48)*direction
                for z in (.19,.675):
                    m.box("metal",x,.154,z,.324,.029,.052,IRON,.006)
                    for bolt in (-.116,.116):
                        m.rod((x+bolt,.165,z),(x+bolt,.189,z),.018,BRASS,"metal",7)
                for k in range(8):
                    y=x+m.rng.uniform(-.135,.135)
                    fieldstone(m,y,.023,-2.61+.284*k,.82,.345,.33,weather=.8)
    patina.timber(m)


def roof_plane(m,bottom,top,rad,cap):
    """Cover one face of a four-sided spire with diminishing split slates."""
    blue=(.222,.309,.342)
    green=(.251,.327,.303)
    m.face("slate",[(rad,rad,bottom),(-rad,rad,bottom),(-cap,cap,top),(cap,cap,top)],tint(blue,.581))
    pitch=unit((0.,top-bottom,rad-cap))
    length=((rad-cap)**2+(top-bottom)**2)**.5
    # Seen from the passage, the roof needs the backs of the sheathing
    # boards. Clip each end to a hip rafter and join the two roof slopes.
    boards=ceil(length/.155)
    for i in range(boards):
        a,b=i/boards,(i+1)/boards
        x,y=rad+(cap-rad)*a,rad+(cap-rad)*b
        g,h=bottom+(top-bottom)*a,bottom+(top-bottom)*b
        ring=[(x,x,g),(-x,x,g),(-y,y,h),(y,y,h)]
        m.prism("boards",ring,mul(pitch,-.064),m.varied(DRIFT,.18))
    for offset in (-.681,-.334,0.,.334,.681,.977):
        m.beam((rad*offset,rad-.073,bottom-.094),(cap*offset,cap-.069,top-.084),
               .115 if offset>.9 else .083,.097,m.varied(OILED,.113),chamfer=.009)
    n=ceil(length/.204)
    for row in range(n):
        low,high=row/n,(row+1)/n
        a,b=rad+(cap-rad)*low,rad+(cap-rad)*high
        g,h=bottom+(top-bottom)*low,bottom+(top-bottom)*high
        count=max(2,round(2.*a/m.rng.uniform(.193,.253)))
        # Redirect a cut near a hip instead of tapering every whole slate into
        # a point. Small wavers on the leading edge keep the eaves from tiling.
        edges=[-1.]+[(i+m.rng.uniform(-.21,.21))*2./count-1. for i in range(1,count)]+[1.]
        for left,right in zip(edges,edges[1:]):
            tone=m.varied(mix(blue,green,m.rng.random()),.257)
            lift=m.rng.uniform(.029,.044)
            l,r=left*a+.002,right*a-.002
            u,v=left*b+.002,right*b-.002
            p=[add((l,a,g+m.rng.uniform(-.014,.004)),mul(pitch,lift)),
               add((r,a,g+m.rng.uniform(-.012,.004)),mul(pitch,lift)),
               add((v,b,h+.005),mul(pitch,.011)),add((u,b,h+.005),mul(pitch,.011))]
            m.prism("slate",p,mul(pitch,-.025),tone)
    copper=colour("4e796c")
    a=(rad+.023,rad+.023,bottom+.012)
    span=sub((cap+.023,cap+.023,top+.018),a)
    m.beam(a,add(a,span),.118,.075,copper,"metal",.012)
    # Carry the fasteners on the outside of the actual hip cover. The
    # same normal works at the steep pitch and on the flared lower eave.
    normal=unit(cross(span,cross((0.,0.,1.),span)))
    for i in range(0,n,2):
        k=(i+.28)/n
        pivot=add(a,mul(span,k))
        m.rod(add(pivot,mul(normal,.030)),add(pivot,mul(normal,.043)),.014,BRASS,"metal",9,.010)


def bind(m):
    """Oak braces, pegs and straps borne by one side of the open stage."""
    for side in (-1,1):
        for h in (8.06,9.97):
            x=side*1.454
            m.box("metal",x,1.51,h,.281,.254,.081,IRON,.007)
            for dx in (-.089,.089):
                m.rod((x+dx,1.625,h),(x+dx,1.659,h),.017,BRASS,"metal",8)
        m.box("wood",side*1.32,1.59,8.48,.24,.209,.093,DRIFT,.013)
    for x in (-1.84,-1.47,-1.02,-.59,-.184,.175,.589,1.021,1.462,1.827):
        m.beam((x,1.45,10.43),(x,2.242,10.326),.098,.136,m.varied(OILED),chamfer=.017)
        m.rod((x,2.232,10.335),(x,2.281,10.335),.013,IRON,"metal",8)


def roller(m):
    """The lever wheel, axle straps and rope groove pivot with the bronze."""
    from Hamlet.handwork import cord
    y=.967
    m.rod((0,-1.45,0),(0,1.45,0),.074,IRON,"metal",14)
    m.rod((0,y-.12,0),(0,y+.12,0),.154,OAK,"wood",18)
    for a,r in ((-.047,.919),(.047,.919),(0.,.888)):
        mat,col=("wood",OAK) if a else ("wood",OILED)
        path=[(r*cos(pi*i/32),y+a,r*sin(pi*i/32)) for i in range(64)]
        cord(m,path,.032,col,mat=mat,loop=True)
    for i in range(12):
        t=i*pi/6.
        p,q=cos(t),sin(t)
        m.beam((.126*p,y,.126*q),(.897*p,y,.897*q),.063,.055,DRIFT,chamfer=.006)
        m.rod((.871*p,y-.091,.871*q),(.871*p,y+.09,.871*q),.019,IRON,"metal",8)
    for side in (-1,1):
        m.box("metal",side*.2,.208,-.055,.052,.091,.336,IRON,.009)
        m.beam((side*.2,.219,-.225),(side*.139,.111,-.352),.039,.042,IRON,"metal")
    patina.timber(m)


def sally(kit):
    """Braided bell pull. Local zero is the rim of the bottom knot."""
    from Hamlet.handwork import cord
    m=kit.mesh("Signal_Pull",False,movable=True)
    buff=colour("bb9f71")
    m.rod((0.,0.,.023),(0.,0.,3.45),.013,buff,"cloth",9)
    for k in range(3):
        route=[]
        for i in range(182):
            h=.043+i*.013
            t=h*53.+2*pi*k/3.
            route.append((.009*cos(t),.009*sin(t),h))
        cord(m,route,.0086,m.varied(buff,.211),sides=5,mat="cloth")
    m.turned(0.,0.,.028,[(0.,.021),(.018,.05),(.062,.052),(.087,.028)],
             OILED,"wood",10)
    for i in range(17):
        height=.117+i*.024
        shade=(colour("9c4530"),buff,colour("31494d"))[(i//3)%3]
        r=.033+.014*sin(i*pi/16)
        m.turned(0.,0.,height,[(0.,r-.002),(.012,r),(.024,r-.002)],shade,"cloth",9)
    m.turned(0.,0.,.528,[(0.,.034),(.027,.036),(.051,.019)],BRASS,"metal",14)
    loop=[(.079*cos(pi*i/16),0.,-.076+.125*sin(pi*i/16)) for i in range(32)]
    cord(m,loop,.012,buff,mat="cloth",loop=True)
    return m


def vane(kit):
    """The arrow points upwind. Its axis intersects the copper finial."""
    m=kit.mesh("Signal_Vane",False,movable=True)
    zinc=colour("487562")
    m.beam((-.756,0,0),(.715,0,0),.038,.036,IRON,"metal")
    m.prism("metal",[(-.788,0,0),(-.425,0,.142),(-.425,0,-.116)],(0,.026,0),BRASS)
    m.turned(0.,0.,-.086,[(0.,.058),(.017,.068),(.159,.066),(.179,.042)],BRASS,"metal",12)
    m.prism("metal",[(.25,0,0),(.698,0,.248),(.698,0,-.162)],(0,.022,0),zinc)
    for i in range(3):
        x=.414+.092*i
        m.post(x,.014,-.044-.035*i,.084+.043*i,.019,.032,c=BRASS,mat="metal")
    return m


def interior(m):
    """A hatch, access ladder and a hand lamp in the ringing chamber."""
    for side in (-1,1):
        for x in (-1.255,-.626,.153,.96,1.27):
            m.beam((x,side*1.6,3.319),(x,0.,3.319),.179,.241,m.varied(OILED),chamfer=.017)
        for i in range(6):
            m.box("boards",(i-2.5)*.443,side*.73,3.435,.438,1.49,.059,m.varied(DRIFT,.22),.008)
    for x in (-.759,-.24):
        m.post(x,-1.216,.099,3.334,.066,.088,c=m.varied(OAK),chamfer=.009)
    for i in range(11):
        z=.354+i*.265
        m.rod((-.797,-1.217,z),(-.202,-1.217,z),.024,m.varied(OAK),"wood",9)
    m.box("boards",-.51,-1.,3.354,.81,.76,.063,DRIFT,.011)
    m.rod((.935,.967,3.361),(.935,.967,9.96),.018,colour("8e7456"),"cloth",7)
    m.turned(.935,.967,3.247,[(0.,.061),(.013,.072),(.021,.051),(.161,.064),(.179,.092)],IRON,"metal",12)
    for x in (-1.27,1.22):
        for sign in (-1,1):
            m.beam((x,sign*1.25,2.411),(x,sign*.627,3.307),.14,.139,OILED,chamfer=.012)
    # Iron lamp bracket cantilevered off the inside face of the bridge wall.
    with m.frame((-.224,1.268,1.786),180.):
        m.box("metal",0.,0.,.243,.116,.077,.464,IRON,.009)
        m.rod((0.,0.,.392),(0.,.442,.392),.024,IRON,"metal",9)
        m.rod((0.,0.,.139),(0.,.397,.394),.017,IRON,"metal",7)
        m.rod((0.,.398,.391),(0.,.398,.272),.008,IRON,"metal",7)
        m.turned(0.,.398,-.045,[(0.,.104),(.043,.123),(.062,.095)],BRASS,"metal",8)
        m.turned(0.,.398,.199,[(0.,.134),(.031,.131),(.07,.057),(.107,.034)],IRON,"metal",8)
        m.rod((0.,.398,-.002),(0.,.398,.209),.092,colour("d19b54"),"lamp",8)
        for j in range(4):
            t=pi*(j+.5)/2.
            m.post(.084*cos(t),.398+.084*sin(t),-.003,.223,.017,.017,IRON,"metal")


def jambs(m,r,ruined):
    """Deep dressed reveals with projecting imposts at the springing line."""
    for side in (-1,1):
        for i in range(7):
            h=.267
            z=.151+h*i
            b=.337 if not i%2 else .282
            x=side*(r+.5*b)
            m.box("gneiss",x,1.665,z+.5*h,b,.646,h-.003,m.varied(LIME,.214),.009)
            with m.frame((x,1.983,0.)):
                rubble(m,-b*.5,b*.5,lambda x:z,lambda x:z+h,width=.7,depth=.044,
                       age=.9 if ruined else .129,ashlar=True,sill=.719)
        m.box("gneiss",side*(r+.166),1.665,2.035,.417,.774,.169,LIME,.021)


def plaque(m):
    """Four bronze numerals, read from outside in the face's local frame."""
    m.box("gneiss",0.,1.911,3.368,1.126,.132,.366,mix(LIME,ASH,.3),.015)
    m.box("metal",0.,1.982,3.365,.926,.032,.277,colour("354945"),.012)
    # The right of an observer looking toward -Y is +X in this frame.
    for index,glyph in enumerate("1848"):
        x=-.282+.188*index
        def stroke(a,b,width=.015):
            def face(p):
                return x+.101*p[0],2.008,3.36+.099*p[1]
            m.beam(face(a),face(b),.018,width,colour("d5bd85"),"metal")
        if glyph=="1":
            stroke((-.453,.606),(0.,1.))
            stroke((0.,-1.),(0.,1.),.026)
            stroke((-.437,-1.),(.434,-1.))
        if glyph=="4":
            stroke((.234,-1.),(.234,1.),.026)
            stroke((.234,1.),(-.62,-.373))
            stroke((-.621,-.373),(.558,-.373))
        if glyph=="8":
            for y,r in ((.481,.436),(-.49,.511)):
                def point(a):
                    return r*cos(a),y+r*sin(a)
                for k in range(14):
                    stroke(point(pi*k/7.),point(pi*(k+1)/7.))
    for side in (-1,1):
        m.rod((side*.421,1.995,3.37),(side*.421,2.017,3.37),.023,BRASS,"metal",9)


def lighting(origin):
    """Small, shadowless sources contained in the lower bell chamber."""
    from common import fill
    for night in (True,False):
        key="Lamp" if night else "DayBounce"
        at=(-.224,.719,1.922) if night else (-.058,.014,1.628)
        fill(add(origin,at),"Watch | "+key,"Vale.TowerLight."+key,"Signals",10.2 if night else 6.35,
             1.09 if night else 1.68,(1.,.51,.218) if night else (.91,.957,1.),
             source=.06 if night else .32,soft=.13 if night else .48,specular=.24 if night else .094,night=night)
