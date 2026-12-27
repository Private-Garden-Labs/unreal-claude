"""Street trades for the eight RegionServices slots. All dimensions in cm.

Local X runs along a storefront and +Y points inside. Keep the centre aisle
and the rear diagnostic board clear. Only use materials present in the two
regional assemblies, so existing district and workshop actors stay linked.
"""
from town_mesh import *

LIBRARY, PRESS, EXCHANGE, DISPATCH, WORKSHOP, MARKET, DEPOT = range(7)
ink, night, bottle, jade, verdigris, oxblood, clay, wheat, cream, bronze, copper, gold = map(rgb, (
    '242524','1b3641','16372f','297360','5e907d','752d24','b7552e','db9b42',
    'faedca','79522d','b26742','e7bf66'))
oak=(.55,.32,.16)
espresso=(.23,.12,.06)
paper=(.91,.80,.60)
linen=(1.,.94,.76)
bulb=(1.,.61,.19)
metal=rgb('303637')
volumes=(night,oxblood,bottle,copper,bronze,jade,rgb('5a2033'),rgb('826039'),rgb('2e4567'))

def ring(x,y,z,r,bar,col,depth=5,segments=24,start=0,end=m.tau):
    def p(i):
        a=start+(end-start)*i/segments
        return (x+r*m.cos(a),y,z+r*m.sin(a))
    for j in range(segments):
        rail(flat,p(j),p(j+1),depth,bar,col)

def wheel(x,y,z,r,teeth=0):
    ring(x,y,z,r,8,ink,10,32)
    ring(x,y-5,z,r-3,3,brass,2,32)
    for i in range(8):
        a=m.tau*i/8
        rail(flat,(x,y,z),(x+(r-2)*m.cos(a),y,z+(r-2)*m.sin(a)),8,6,metal)
    for i in range(teeth):
        a=m.tau*i/teeth
        rail(flat,(x+(r+1)*m.cos(a),y,z+(r+1)*m.sin(a)),
             (x+(r+10)*m.cos(a),y,z+(r+10)*m.sin(a)),10,10,metal)
    rod(flat,(x,y+11,z),(x,y-12,z),r*.22,bronze,14)
    rod(flat,(x,y-12,z),(x,y-16,z),r*.12,brass,12)

def crest(x,y,z,w):
    # Gilt leaves of an open book on a dark enamel field.
    for s in (-1,1):
        for i,col in enumerate((brass,night,cream)):
            dz=i*w*.055
            points=[(x,y-i*2,z+dz),(x+s*w*.49,y-i*2,z+w*.11+dz),
                    (x+s*w*.49,y-i*2,z+w*.4+dz),(x+s*w*.21,y-i*2,z+w*.39+dz),
                    (x,y-i*2,z+w*.30+dz)]
            face(flat,points if s>0 else points[::-1],col)
        for k in range(3):
            rail(flat,(x+s*w*.085,y-5,z+w*(.19+.065*k)),(x+s*w*.37,y-5,z+w*(.25+.065*k)),2,1.8,bronze)
    box(flat,x,y-5,z+w*.26,4,3,w*.32,brass)

def arched_light(x,y,z,r,paint):
    # Round-headed leaded lights with deep, individually cut stone surrounds.
    box(flat,x,y,z-55,2*r,16,112,night)
    rod(flat,(x,y+7,z),(x,y-8,z),r,night,40)
    for j in range(13):
        a,b=m.pi*j/13+.008,m.pi*(j+1)/13-.008
        def arc(t,d):return (x+d*m.cos(t),z+d*m.sin(t))
        panel(stone,[arc(a,r),arc(a,r+19),arc(b,r+19),arc(b,r)],y-19,28,warm if j%2 else ivory)
    for s in (-1,1):
        box(stone,x+s*(r+10),y-6,z-55,20,27,115,warm)
        box(stone,x+s*(r+10),y-8,z,33,40,12,ivory)
    box(stone,x,y-5,z-115,r*2+66,54,18,ivory)
    ring(x,y-13,z,r-6,5,paint,6,20,0,m.pi)
    for a in range(1,8):
        t=a*m.pi/8
        rail(flat,(x,y-14,z),(x+(r-7)*m.cos(t),y-14,z+(r-7)*m.sin(t)),5,3,brass)
    for j in range(-2,3):box(flat,x+j*.44*r,y-14,z-54,5,7,110,paint)
    for j in (0,-52,-106):box(flat,x,y-14,z+j,2*r,6,6,paint)
    rod(flat,(x,y-15,z),(x,y-19,z),14,gold,16)

def cupola(x,y,z,r):
    # Faceted patinated copper dome with raised seams and a clerestory drum.
    for dz,rad,h,c in [(0,1.12,23,bronze),(23,1.03,9,brass),(32,.96,94,night),
                       (126,1.10,12,bottle),(138,1.13,9,verdigris)]:
        pole(x,y,z+dz,h,r*rad,c,n=24)
    levels=[(r*m.cos(a),z+147+r*.84*m.sin(a)) for a in (0,.23,.47,.73,.96,1.22,1.45)]
    for j in range(12):
        t=j*m.tau/12
        def v(rad,h):return (x+rad*m.cos(t),y+rad*m.sin(t),h)
        rod(flat,v(r,z+25),v(r,z+130),9,verdigris,8)
        for k,((r1,h1),(r2,h2)) in enumerate(zip(levels,levels[1:])):
            if not j:pole(x,y,h1,h2-h1,r1,verdigris,n=24,r2=r2)
            rod(flat,v(r1,h1),v(r2,h2),3.7,bottle,6)
    top=levels[-1][1]
    pole(x,y,top-5,21,r*.2,bronze,n=16)
    pole(x,y,top+15,83,12,brass,n=12,r2=1)
    pole(x,y,top+29,20,14,gold,n=12,r2=9)

def window_garden(x,y,z,w):
    # Cedar troughs of native daisies and long blue-green leaves.
    box(timber,x,y,z+22,w,61,44,oak)
    for dz in (7,37):box(flat,x,y,z+dz,w+5,64,5,bottle)
    box(timber,x,y,z+46,w+6,67,6,walnut)
    box(flat,x,y,z+50,w-9,48,4,espresso)
    for j in range(19):
        root=(x+rng.uniform(-.45,.45)*w,y+rng.uniform(-19,19),z+51)
        tip=plus(root,(rng.uniform(-13,13),rng.uniform(-12,10),rng.uniform(23,51)))
        rail(flat,root,tip,2,2,bottle)
        for k in range(4):
            a=k*m.pi/2+j
            d=(m.cos(a),m.sin(a),0)
            end=plus(root,plus(mul(d,26),(0,0,rng.uniform(14,32))))
            mid=plus(mul(plus(root,end),.5),(0,0,9))
            edge=(-d[1]*6,d[0]*6,0)
            pts=[root,plus(mid,edge),end,sub(mid,edge)]
            c=rng.choice((jade,verdigris,bottle))
            for q in (pts,pts[::-1]):face(flat,q,c)
        petal=rng.choice((cream,cream,wheat,clay))
        for k in range(6):
            a=k*m.pi/3+j
            v=plus(tip,(7*m.cos(a),-2+3*m.sin(a),6*m.sin(a)))
            rod(flat,tip,v,2,petal,4,3.8)
        rod(flat,tip,plus(tip,(0,-3,3)),3,bronze,6)

def chandelier(y):
    pole(0,y,289,63,2.7,brass,n=10)
    for h,r in ((277,8),(286,15),(296,9),(331,11)):
        pole(0,y,h,9,r,bronze,n=12,r2=r*.67)
    for j in range(6):
        a=j*m.pi/3
        x,b=58*m.cos(a),y+58*m.sin(a)
        elbow=(x*.72,y+(b-y)*.72,269)
        rod(flat,(0,y,288),elbow,2.6,brass,8)
        rod(flat,elbow,(x,b,279),2.6,brass,8)
        pole(x,b,277,7,11,bronze,n=14,r2=15)
        pole(x,b,284,12,9,(.38,.22,.11),lit,12,14)
        pole(x,b,296,11,14,(.38,.22,.11),lit,12,8)
        pole(x,b,307,3,9,brass,n=12,r2=10)

def library(eu,h,tile):
    if eu:
        # A steep red-tiled archive hall, with a large rose window.
        peak=h+402
        for y in (-37,769):panel(brick,[(-508,h),(508,h),(0,peak)],y,28,honey)
        for s in (-1,1):
            crossroof(s*564,h-21,0,peak+27,371,1005,warm,tile)
            for y in (-134,876):
                rail(timber,(s*565,y,h-21),(0,y,peak+27),30,32,espresso)
                rail(flat,(s*559,y-18,h-20),(0,y-18,peak+21),7,8,brass)
            rail(flat,(s*496,-75,h+5),(0,-75,peak-7),32,21,cream)
        rod(flat,(0,-145,peak+27),(0,890,peak+27),13,clay,12)
        pole(0,-95,peak+30,106,10,brass,n=10,r2=2)
        for s in (-1,1):
            arched_light(332*s,-39,520,87,bottle)
            for x in (185,482):
                box(stone,s*x,-36,337,44,55,681,warm)
                for z in (44,316,646):box(stone,s*x,-45,z,63,68,22,ivory)
        for z in (372,692):box(stone,0,-36,z,1060,61,24,ivory)
        for i in range(9):box(timber,(i-4)*35,-35,491,18,38,227,espresso)
        box(flat,0,-63,486,308,14,191,night)
        crest(0,-73,427,185)
        z=h+139
        rod(flat,(0,-41,z),(0,-71,z),137,night,40)
        for r,c,w in ((143,cream,17),(132,bronze,8),(120,gold,4),(43,gold,6)):
            ring(0,-82,z,r,w,c,11,40)
        for i in range(12):
            a=m.tau*i/12
            cx,cz=77*m.cos(a),z+77*m.sin(a)
            rod(lit,(cx,-72,cz),(cx,-75,cz),29,((.35,.04,.018),(.025,.19,.115),(.05,.12,.32))[i%3],16)
            ring(cx,-78,cz,29,4,brass,5,16)
            rail(flat,(0,-81,z),(cx,-81,cz),4,4,gold)
        rod(flat,(0,-82,z),(0,-87,z),32,gold,20)
        for x in (-422,422):window_garden(x,-136,7,130)
    else:
        # A small Carnegie-style reading room with a colonnaded portico.
        box(iron,0,382,h,1065,876,16,verdigris)
        for x in (-317,0,317):arched_light(x,-35,536,92,bottle)
        for s in (-1,1):
            for j in range(15):box(stone,482*s,-28,25+j*46,64 if j%2 else 81,64,44,ivory)
        for z,d,t,c in ((672,44,19,brass),(696,86,30,cream),(723,101,15,bottle),(738,105,14,cream)):
            box(flat,0,-27,z,1080,d,t,c)
        for i in range(-12,13):box(stone,i*43,-52,658,22,56,28,warm)
        cupola(0,320,709,153)
        box(wood,0,-126,3,1105,255,8,oak)
        box(stone,0,-113,303,1083,301,38,warm)
        box(stone,0,-230,350,1085,76,71,ivory)
        for x in (-464,-176,176,464):
            for z,r,d in ((7,36,22),(29,32,14),(43,27,9),(253,27,12),(265,33,10),(275,36,13)):
                pole(x,-206,z,d,r,ivory,stone,16)
            pole(x,-206,52,201,23,warm,stone,16,20)
            for i in range(12):
                a=m.tau*i/12
                rod(flat,(x+23*m.cos(a),-206+23*m.sin(a),53),
                    (x+20*m.cos(a),-206+20*m.sin(a),253),2.6,trim,6)
        for z in (285,386):box(stone,0,-227,z,1125,124,18,ivory)
        panel(stone,[(-552,397),(552,397),(0,552)],-260,262,warm)
        panel(flat,[(-470,410),(470,410),(0,534)],-264,6,bottle)
        for s in (-1,1):
            rail(flat,(s*558,-279,397),(0,-279,555),37,17,cream)
            rail(flat,(s*492,-276,408),(0,-276,539),9,5,gold)
        crest(0,-271,418,157)
        for x in (-296,296):
            box(flat,x,-269,446,111,5,5,brass)
            window_garden(x,-236,7,159)

slate_blue=rgb('2a647c')

def awning(x,w,c,eu):
    y=-33 if eu else -266
    n=11 if w>400 else 7
    end=y-(154 if eu else 93)
    top=285 if eu else 270
    for i in range(n):
        xx=x+(i-(n-1)/2)*w/n
        col=c if i%2==0 else cream
        slope(xx,y,top,end,top-43,w/n+.3,flat,col)
        box(flat,xx,end,top-49,w/n,5,15,col)
        rod(flat,(xx,end+2,top-54),(xx,end-3,top-54),w/n*.49,col,14)
    for s in (-1,1):
        xx=x+s*w*.489
        rail(flat,(xx,y,top-84),(xx,end,top-42),5,7,bronze)
    rod(flat,(x-w/2-5,end,top-43),(x+w/2+5,end,top-43),4,brass,8)

def trade_sign(i,side,paint,eu):
    # A two-sided painted blade sign faces the arriving and returning couriers.
    x=side*398
    y=-210 if eu else -354
    z=314
    rail(flat,(x,-19,z+115),(x,y-77,z+115),8,9,ink)
    rail(flat,(x,-32,z+66),(x,y+41,z+115),8,8,ink)
    rod(flat,(x,y-77,z+115),(x,y-93,z+115),11,gold,10,5)
    for s in (-1,1):
        pole(x,y+30*s,z+53,59,2.7,ink,n=7)
        rod(flat,(x,y,z),(x+s*7,y,z),66,ink,32)
        rod(flat,(x+s*7,y,z),(x+s*10,y,z),60,gold,32)
        rod(flat,(x+s*10,y,z),(x+s*12,y,z),56,paint,32)
        def line(a,b,c=cream,t=6):
            rail(flat,(x+14*s,y+a[0],z+a[1]),(x+14*s,y+b[0],z+b[1]),t,t,c)
        def dot(a,b,r,c):
            rod(flat,(x+s*13,y+a,z+b),(x+s*19,y+a,z+b),r,c,16)
        if i==PRESS:
            box(flat,x+s*14,y,z,4,60,66,cream)
            box(flat,x+s*17,y,z+22,3,47,10,paint)
            box(flat,x+s*17,y-13,z+1,3,19,21,paint)
            for k in range(5):box(flat,x+s*17,y+(12 if k<3 else 0),z+9-k*8,3,21 if k<3 else 46,3,paint)
        elif i==EXCHANGE:
            for a,b in [(-31,0),(23,26),(23,-26)]:
                line((0,0),(a,b),gold)
                dot(a,b,11,cream)
            dot(0,0,9,gold)
        elif i==DISPATCH:
            dot(0,0,40,cream)
            for j in range(12):dot(33*m.cos(j*m.pi/6),33*m.sin(j*m.pi/6),2.7,ink)
            for q in [(-12,21),(24,9)]:
                rail(flat,(x+s*22,y,z),(x+s*22,y+q[0],z+q[1]),5,5,ink)
        elif i==WORKSHOP:
            for j in range(10):
                a=j*m.tau/10
                line((20*m.cos(a),20*m.sin(a)),(42*m.cos(a),42*m.sin(a)),cream,12)
            dot(0,0,32,cream)
            rod(flat,(x+s*19,y,z),(x+s*23,y,z),15,paint,16)
        elif i==MARKET:
            for j in range(-2,3):
                b=j*12
                line((b-6,-27),(b+6,-27),gold,11)
            for j in (-1,0,1):
                line((j*23,-21),(j*29,10),cream,7)
                dot(j*21,19+7*(j==0),11,gold)
            line((-38,8),(38,8),cream,7)
        else:
            for a,b in [((0,36),(32,18)),((32,18),(32,-19)),((32,-19),(0,-36)),
                        ((0,0),(32,18)),((0,0),(0,-36)),((0,36),(-32,18)),
                        ((-32,18),(-32,-19)),((-32,-19),(0,-36)),((0,0),(-32,18))]:
                line(a,b)

def storefront(i,side,eu,h,paint,clock,crate):
    trade_sign(i,side,paint,eu)
    y=-133 if eu else -266
    if i in (PRESS,MARKET):
        for s in (-1,1):
            awning(314*s,319,bottle if i==MARKET else oxblood,eu)
            if i==MARKET:produce(314*s,y-9,7)
            else:news_rack(314*s,y-7)
    if i==EXCHANGE:
        # Copper telegraph aerial, with paired ceramic insulators.
        for x in (-372,372):
            pole(x,187,h-60,482,12,walnut,timber,10,8)
            for dz in (298,374):
                box(timber,x,187,h+dz,208,15,12,oak)
                for k in (-76,-38,38,76):
                    pole(x+k,187,h+dz+5,23,4,bronze,n=6)
                    for d in (11,20):pole(x+k,187,h+dz+d,6,8,verdigris,n=9)
                def point_at(t):return (x*t,187,h+dz+18-60*(1-t*t))
                if x>0:
                    for j in range(12):rod(flat,point_at(j/6-1),point_at((j+1)/6-1),1.25,ink,5)
            pole(x,187,h+418,39,4,brass,r2=1)
        for s in (-1,1):
            # Street call boxes with a brass bell & outgoing letter slot.
            x=320*s
            box(timber,x,y,69,105,66,126,oak)
            box(flat,x,y-35,70,91,5,98,paint)
            box(flat,x,y-40,89,61,6,11,brass)
            box(flat,x,y-44,87,51,3,6,ink)
            box(flat,x,y-40,54,38,4,24,cream)
            box(flat,x,y,139,112,77,12,paint)
            pole(x,y,145,27,19,brass,n=16,r2=6)
    if i==DISPATCH:
        # Railway parcels office. Project the clock above a deep platform canopy.
        cy=-161 if eu else -294
        box(timber,0,cy*.5,458,176,-cy+17,183,espresso)
        # Redgum's clock was stopped by the flood. Bell Street is still
        # set to the hour of the postmaster's reopening ceremony.
        clock(cy-13,477,72,10 if eu else 4,10 if eu else 12)
        for s in (-1,1):
            rail(flat,(s*107,cy,371),(s*58,cy,452),8,8,brass)
            rail(flat,(s*66,cy,388),(s*66,-45,388),10,11,bronze)
        for s in (-1,1):
            x=s*319
            box(timber,x,y,73,226,66,19,walnut)
            for dx in (-86,86):beam(x+dx,y,7,66,13,35,oak)
            for dz,c in [(0,oxblood),(49,bottle)]:
                px=x+s*(27 if dz else 9)
                box(flat,px,y,105+dz,107-dz*.45,50,43,c)
                for dx in (-29,29):box(flat,px+dx,y,105+dz,8,54,46,brass)
                box(flat,px,y-28,105+dz,21,5,12,cream)
            box(flat,x,y,178,34,10,7,bronze)
    if i==WORKSHOP:
        # A sawtooth vent over the engine room, with a cast-iron maker's mark.
        if eu:
            wheel(0,-153,h+132,89,20)
        else:
            for j in range(3):
                x=(j-1)*300
                box(brick,x,372,h+48,298,708,100,warm)
                panel(brick,[(x-149,h+97),(x+149,h+97),(x-149,h+244)],-29,755,warm)
                crossroof(x-163,h+251,x+156,h+91,341,821,verdigris,iron)
                for k in range(3):box(flat,x-112+k*49,-34,h+144-k*8,35,14,66-16*k,night)
        # Tall bonded-brick flue above the engine room.
        for j in range(7):
            pole(352,440,h-145+j*92,94,83-5*j,honey,brick,12,78-5*j)
            pole(352,440,h-59+j*92,10,82-5*j,ink,n=12)
        for dz,r in ((480,68),(516,73)):
            pole(352,440,h+dz,20,r,warm,brick,12)
        pole(352,440,h+534,4,49,ink,n=12)
        for s in (-1,1):
            x=320*s
            box(timber,x,y,51,168,77,87,espresso)
            box(flat,x,y-4,92,190,84,12,bronze)
            wheel(x,y-37,164,60,18)
            wheel(x+s*78,y-50,114,25,10)
    if i==DEPOT:
        # Loft doors, crossed braces and a pulley beam visible from the street.
        mid=h+120 if eu else h+161
        if not eu:
            panel(siding,[(-461,h+67),(461,h+67),(0,h+340)],-34,39,warm)
            for s in (-1,1):rail(timber,(s*467,-57,h+68),(0,-57,h+347),20,22,walnut)
        box(timber,0,-103,mid,253,66,201,espresso)
        for sign in (-1,1):
            box(wood,61*sign,-142,mid,116,14,185,oak)
            for h0 in (-84,84):box(flat,sign*62,-154,mid+h0,118,9,13,cream)
            for dx in (-1,1):
                rail(flat,(13*sign,-156,mid-78*dx),(109*sign,-156,mid+78*dx),9,12,cream)
        box(timber,0,-138,mid+119,28,292,21,espresso)
        rod(flat,(-7,-255,mid+92),(7,-255,mid+92),21,bronze,14)
        pole(0,-256,mid+21,66,2.5,ink,n=7)
        ring(0,-256,mid+9,12,5,brass,6,13,-m.pi*.85,m.pi*.5)
        # Winch beam and a two-fall pulley with a sling around a cargo crate.
        x=-313
        end=y-82
        beam(x,y+12,7,278,21,24,walnut)
        rail(timber,(x,y+14,267),(x,end-55,267),23,19,oak)
        rail(timber,(x,y+15,177),(x,end,260),11,21,walnut)
        rod(flat,(x-9,end,251),(x+9,end,251),18,bronze,16)
        for dx in (-9,9):
            pole(x+dx,end,177,73,2,brass,n=6)
            rail(flat,(x,end,183),(x+dx*5,end,93),4,4,bronze)
            box(flat,x+dx*4,end,109,6,89,98,ink)
        crate(x,end,62,107,85,92)
        if eu:
            for dx,b in ((-51,0),(50,0),(0,69)):crate(314+dx,y,7+b,98,87,69)
        else:
            from high_street import flood_bike
            flood_bike(322,y)
        for k in (-1,1):
            x=k*172
            box(timber,x,-54,140,66,18,256,oak)
            for dz in (38,244):box(flat,x,-67,dz,76,8,13,ink)
            rail(timber,(x-30,-68,37),(x+30,-68,240),7,8,walnut)

def routing():
    # Signal cabin by the gate. Red and green semaphore arms divide traffic.
    for j in (-1,1):
        x=-896+j*137
        pole(x,-2450,477,337,11,espresso,timber,10,8)
        for k in (574,634,718,801):pole(x,-2450,k,9,14,brass,n=10)
        rail(flat,(x,-2450,716),(x+j*138,-2450,716+j*51),12,33,oxblood if j<0 else jade)
        rail(flat,(x+j*90,-2450,716+j*33),(x+j*111,-2450,716+j*41),13,34,cream)
        rod(flat,(x,-2458,716),(x,-2472,716),20,ink,14)
        rod(lit,(x,-2472,716),(x,-2476,716),13,(1,.045,.01) if j<0 else (.12,1.,.51),14)
    # Brass route selectors and pole-mounted telltales at the counter.
    for j in range(6):
        x=-1090+j*71
        box(flat,x,-2644,180,51,64,10,metal)
        p=(x,-2644+(-1)**j*22,236)
        rod(flat,(x,-2644,181),p,3.8,brass,7)
        rod(flat,p,plus(p,(0,0,19)),8,oxblood if j%2 else jade,10)
        box(flat,x,-2685,294,46,12,51,ink)
        rod(lit,(x,-2678,294),(x,-2671,294),11,bulb,12)

def desk(x,y,w,d,h):
    for i in (-1,1):
        for j in (-1,1):beam(x+i*(w/2-9),y+j*(d/2-9),7,h,10,10,espresso)
        box(timber,x+i*(w/2-9),y,29,8,d-16,9,oak)
    box(timber,x,y,h-12,w-8,d-8,20,walnut)
    box(wood,x,y,h-3,w,d,6,honey)

def bankers_lamp(x,y,z):
    for dz,r,h in ((0,14,4),(4,9,4),(8,2,37),(39,4,6)):
        pole(x,y,z+dz,h,r,brass,n=10)
    rod(flat,(x-22,y,z+43),(x+22,y,z+43),2,brass,8)
    for j in range(8):
        def p(a,b):return (x+a,y+13*m.cos(m.pi*b/8),z+43+12*m.sin(m.pi*b/8))
        face(flat,[p(-21,j),p(-21,j+1),p(21,j+1),p(21,j)],jade)
    rod(lit,(x-17,y,z+43),(x+17,y,z+43),5,(.35,.24,.085),10)

def shelves(s,ys,zs):
    for y in ys:
        box(timber,s*437,y,(zs[-1]+zs[0])/2,61,9,zs[-1]-zs[0]+7,walnut)
    for z in zs:box(timber,s*438,(ys[0]+ys[-1])/2,z,62,ys[-1]-ys[0]+10,6,oak)

def stacks(s,eu):
    # A ladder rail and three bays of clothbound and gilt-tooled books.
    bays=[65,267,477,682]
    levels=[44+i*40 for i in range(7)]
    shelves(s,bays,levels)
    box(timber,s*467,374,156,12,626,300,espresso)
    for z in (25,292,305):box(timber,s*439,374,z,82,642,13,walnut)
    for y in bays:
        box(timber,s*404,y,161,13,19,267,espresso)
        for z in (41,278):box(flat,s*400,y,z,16,24,9,brass)
    for y0,y1 in zip(bays,bays[1:]):
        for z in levels[:-1]:
            y=y0+10
            while y<y1-18:
                w=rng.choice((7,8,9,11,13))
                h=rng.uniform(24,33)
                c=rng.choice(volumes)
                box(flat,s*434,y+w/2,z+3+h/2,36,w-.65,h,c)
                # Raised spine bands stay readable from the aisle.
                for k in (6,h-3):
                    box(flat,s*415,y+w/2,z+3+k,2,w-.9,1.3,brass)
                if rng.random()<.54:box(flat,s*415,y+w/2,z+h*.7,2,w*.68,4,cream)
                y+=w
    rod(flat,(s*384,57,289),(s*384,701,289),3,brass,10)
    if s==1:
        for dy in (-24,24):
            rail(timber,(s*325,131+dy,9),(s*386,131+dy,294),7,8,oak)
            rod(flat,(s*384,dy+124,292),(s*384,dy+138,292),8,ink,10)
        for j in range(10):
            box(wood,s*(330+6*j),131,24+j*27,12,52,5,warm)
    desk(s*303,399,102,299,87)
    for y in (310,504):
        box(flat,s*301,y,87.7,66,95,1,bottle if eu else oxblood)
        # Open folio on its leather writing mat.
        for j in (-1,1):
            box(flat,s*298,y+14*j,89,42,29,3,bronze)
            box(flat,s*298,y+14*j,91,39,26,3,linen)
            for k in range(6):box(flat,s*(287+4*k),y+14*j,92.9,.8,17+rng.random()*5,.45,bronze)
        desk(s*213,y,50,51,53)
        box(flat,s*213,y,54,49,51,5,oxblood)
        for k in (-19,19):beam(s*191,y+k,45,103,6,6,walnut)
        for zz in (82,97):box(timber,s*191,y,zz,8,48,9,oak)
    for y in (358,455):bankers_lamp(s*304,y,87)
    for k in range(4):box(flat,s*304,400,91+k*7,37,29,6,rng.choice(volumes))
    # Catalogue drawers at each end of the service board.
    box(timber,s*357,694,83,147,94,152,walnut)
    for j in range(5):
        for k in range(3):
            x=s*(311+k*46)
            box(wood,x,643,28+j*28,41,9,23,oak)
            box(flat,x,636,30+j*28,25,6,9,brass)
            box(flat,x,632,30+j*28,17,2,5,cream)
    box(wood,s*357,694,165,155,100,12,honey)

def news_rack(x,y):
    # Folded broadsheets with mastheads, columns, and block illustrations.
    for j in (-1,1):beam(x+j*83,y,7,160,11,24,walnut)
    for row in range(2):
        z=44+row*68
        box(timber,x,y,z+29,174,9,63,espresso)
        for k in (-1,0,1):
            q=x+54*k
            box(flat,q,y-11,z+28,49,11,62,linen)
            box(flat,q,y-18,z+49,43,3,8,oxblood if k==1 else night)
            box(flat,q-10,y-18,z+31,20,2,19,bronze if row else slate_blue)
            for j in range(5):
                box(flat,q+(11 if j<3 else 0),y-18,z+38-7*j,18 if j<3 else 42,2,2,metal)
        box(timber,x,y-15,z,182,29,9,oak)

def printing_press():
    for x in (-415,-258):
        box(flat,x,412,31,53,293,33,metal)
        for y in (304,521):
            pole(x,y,36,202,9,bottle,n=10)
            for z in (59,103,226):pole(x,y,z,14,14,brass,n=10)
    box(flat,-336,412,242,196,272,17,bottle)
    box(wood,-336,412,104,197,288,14,oak)
    box(flat,-330,411,114,141,245,6,linen)
    for y in (320,409,499):
        rod(flat,(-442,y,157),(-234,y,157),39,metal,18)
        rod(flat,(-244,y,157),(-218,y,157),17,brass,12)
        rod(flat,(-439,y,201),(-222,y,201),11,copper,14)
    wheel(-336,283,161,78)
    rod(flat,(-336,276,161),(-336,229,161),6,brass,10)
    rail(flat,(-336,229,161),(-281,229,177),11,11,metal)
    rod(timber,(-281,229,177),(-281,193,177),6,walnut,8)
    desk(349,407,168,470,91)
    for y in (218,305,412,523,594):
        for x in (317,386):
            z=rng.randint(12,44)
            box(flat,x,y,91+z/2,62,59,z,linen)
            for dx in (-18,18):box(flat,x+dx,y,92+z,2,61,2,bronze)
            for j in range(5):box(flat,x,y-19+j*8,92+z,40,2,2,ink)
    news_rack(339,676)

def exchange(s):
    desk(s*363,403,166,526,92)
    for y in (158,644):
        for k in range(6):
            box(timber,s*365,y,17+11*k,144,71,10,oak)
            box(flat,s*289,y,17+11*k,8,23,4,brass)
    box(timber,s*451,400,184,45,520,206,walnut)
    for y in (208,336,464,592):
        box(flat,s*423,y,186,14,115,157,bottle)
        rod(flat,(s*413,y,225),(s*405,y,225),28,brass,24)
        rod(flat,(s*405,y,225),(s*402,y,225),24,cream,24)
        rail(flat,(s*400,y,215),(s*400,y+rng.randint(-16,16),241),3,3,oxblood)
        for j in range(6):
            yy=y-42+j*17
            for z in (129,152,177):
                rod(flat,(s*417,yy,z),(s*410,yy,z),5,brass,7)
                rod(flat if j%3 else lit,(s*410,yy,z),(s*408,yy,z),3,ink if j%3 else bulb,6)
            pole(s*318,yy,92,12,4,brass,n=7)
            pole(s*318,yy,104,5,6,cream,n=7)
        for k in range(3):
            yy=y-36+k*32
            wire=[(413,177),(388,167),(365,108),(351,96)]
            for a,b in zip(wire,wire[1:]):
                rod(flat,(s*a[0],yy,a[1]),(s*b[0],yy,b[1]),2.4,(clay,ink,brass)[k],6)
    for y in (149,644):bankers_lamp(s*356,y,92)

def dispatch(s,crate):
    shelves(s,[129,244,360,475,590,705],[48,109,170,231,292])
    for j in range(5):
        for k in range(4):
            y=185+j*115
            z=51+k*61
            if (j+k)%3:
                box(flat,s*431,y,z+23,61,84,46,rng.choice((paper,oak,bronze)))
                box(flat,s*399,y,z+23,5,6,47,cream)
                box(flat,s*397,y+19,z+27,4,18,14,linen)
    desk(s*311,387,102,343,112)
    for k in range(4):
        x=s*311
        y=271+k*76
        pole(x,y,113,13,12,brass,n=10,r2=7)
        pole(x,y,126,6,3,gold,n=7)
    for y in (191,579):
        pole(s*209,y,7,11,21,bronze,n=14,r2=11)
        pole(s*209,y,18,81,4,brass,n=9)
        pole(s*209,y,99,13,9,brass,n=9,r2=6)
    for j in range(9):
        def v(i):
            t=i/9
            return (s*209,191+t*388,94-130*t*(1-t))
        rod(flat,v(j),v(j+1),3.7,oxblood,7)
    crate(340*s,145,7)

def workshop():
    # Tool board and joiner's bench opposite a riveted stationary engine.
    desk(-353,391,178,541,94)
    box(timber,-459,389,191,24,542,180,oak)
    for k in range(9):
        y=168+k*54
        rod(timber,(-436,y,132),(-436,y,227),4,walnut,8)
        box(flat,-435,y,227,20,38,15,metal)
        box(flat,-434,y-12,227,21,11,21,brass)
    for k in range(4):box(wood,-359,476,100+k*11,79,217,9,warm)
    # Screw vise and handle at the bench edge.
    box(flat,-302,244,106,108,67,19,bottle)
    for y in (214,278):
        box(flat,-276,y,132,67,20,47,bottle)
        box(flat,-276,y,154,75,25,9,metal)
    rod(flat,(-275,152,125),(-275,306,125),7,brass,10)
    pole(-275,164,92,76,3,ink,n=7)
    for z in (89,168):pole(-275,164,z,8,6,brass,n=9)
    for x in (274,396):
        box(stone,x,423,27,64,419,40,warm)
        for y in (248,517):beam(x,y,46,149,25,22,espresso)
    rod(flat,(332,245,146),(332,586,146),76,metal,24)
    for y in (246,312,498,587):rod(flat,(332,y-6,146),(332,y+5,146),82,copper,24)
    for x in (291,374):
        for z,r,h,c in [(197,29,26,brass),(223,22,66,copper),(289,29,15,brass)]:
            pole(x,389,z,h,r,c,n=14)
    wheel(332,210,145,91,26)
    wheel(419,185,76,37,12)
    rod(flat,(280,385,272),(230,385,272),9,brass,10)
    pole(230,385,94,178,9,copper,n=10)
    box(flat,230,385,59,46,66,83,metal)

def produce(x,y,z):
    # Orchard bins, divided into small lots for quick collection.
    box(timber,x,y,z+33,227,86,66,walnut)
    for k in (-1,0,1):
        xx=x+k*75
        box(timber,xx,y,z+65,73,91,17,oak)
        for j in (-1,1):
            box(timber,xx+j*36,y,z+76,5,91,29,oak)
            box(timber,xx,y+j*44,z+76,75,5,26,oak)
        box(flat,xx,y-49,z+80,35,3,15,cream)
        for i in range(4):
            for j in range(4):
                a=xx+i*16-24+rng.uniform(-2,2)
                b=y+j*18-28
                h=z+75+rng.uniform(0,6)
                fruit=rng.choice(((clay,red),(gold,wheat),(jade,rgb('95af41')))[k+1])
                pole(a,b,h,10,7,fruit,n=7,r2=9)
                pole(a,b,h+10,5,9,fruit,n=7,r2=4)

def market(s):
    shelves(s,[57,280,510,722],[67,121,175,229,283])
    for j in range(4):
        for k in range(18):
            y=91+35*k
            z=70+j*54
            pole(s*428,y,z,32,12,(oxblood,bottle,bronze,clay)[(k//4+j)%4],n=8)
            pole(s*428,y,z+9,15,12.5,cream,n=8)
            pole(s*428,y,z+32,6,10,brass,n=8)
    for y in (227,444,592):produce(s*281,y,8)
    desk(s*282,336,179,93,97)
    pole(s*282,336,97,32,19,bottle,n=14,r2=11)
    pole(s*282,336,129,24,11,brass,n=16,r2=41)

def depot(s,crate):
    for y in (154,364,577):
        for x in (267,342,417):box(timber,s*x,y,16,15,193,18,walnut)
        for k in range(7):box(wood,s*342,y+28*k-84,28,192,25,7,oak)
        for k in range(rng.randint(1,3)):
            for dy in (-45,45):crate(s*352,y+dy,32+k*68,155,87,68)
        for dy in (-19,19):box(flat,s*268,y+dy,71,6,7,79,ink)
    rail(flat,(s*315,62,297),(s*315,711,297),22,14,metal)
    for y in (125,644):beam(s*315,y,292,349,14,19,oak)

def interior(i,eu,crate):
    if i==LIBRARY:
        for y in (231,564):chandelier(y)
        for x in (-417,-175,175,417):
            box(timber,x,394,344,14,752,21,walnut)
        for y in (119,410,699):
            for s in (-1,1):
                rail(timber,(s*475,y,250),(s*337,y,340),18,16,walnut)
    if i==PRESS:printing_press()
    if i==WORKSHOP:workshop()
    for s in (-1,1):
        if i==LIBRARY:stacks(s,eu)
        if i==EXCHANGE:exchange(s)
        if i==DISPATCH:dispatch(s,crate)
        if i==MARKET:market(s)
        if i==DEPOT:depot(s,crate)
    if i in (LIBRARY,EXCHANGE):
        box(wood,0,391,7.6,277,608,1,oxblood if eu else bottle)
        for s in (-1,1):
            for d in (116,128):
                box(wood,s*d,391,8.25,4,581,1,brass)
                box(wood,0,391+s*(d+158),8.25,255,4,1,brass)
        for j in range(9):
            y=147+61*j
            for s in (-1,1):
                for t in (-1,1):
                    rail(wood,(0,y+19*s,8.2),(27*t,y,8.2),3,1,gold)
