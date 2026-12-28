"""Tools held by working residents, authored in metres around measured grip points."""
from math import cos,sin,tau
from Hamlet.joinery import (Design,OAK,DRIFT,ASH,BRASS,IRON,CREAM,RED,INDIGO,
                            INK,OILED,add,sub,mul,colour,tint,unit,cross,X)
from Hamlet.handwork import cord
from Hamlet.bedding import quilt


def gauge(m):
    """Nell's 5½-foot river staff. The origin is the brass shoe's contact."""
    m.rod((0,0,.015),(0,0,1.668),.018,ASH,"wood",11,.0162,smooth=True)
    m.turned(0,0,0,[(0,.009),(.007,.018),(.064,.021),(.072,.019)],IRON,"metal",10)
    m.turned(0,0,0,[(1.576,.017),(1.621,.022),(1.648,.029),
                    (1.671,.028),(1.684,.013)],OILED,"wood",12)
    ivory,blue=colour("dacdad"),colour("29484f")
    for j in range(10):
        z=.075+j*.1
        m.rod((0,0,z),(0,0,z+.1),.0189,ivory if j%2==0 else blue,"plain",9,caps=False)
        for k,r in ((.05,.003),(.1,.006)):
            m.rod((0,0,z+k-r),(0,0,z+k),.02,RED if k==.1 else INK,"plain",9,caps=False)
    for z in (.075,1.078,1.584):
        m.rod((0,0,z-.01),(0,0,z+.01),.022,BRASS,"metal",10)
    for j in range(8):
        z=1.135+.013*j
        m.rod((0,0,z),(0,0,z+.013),.0208,INDIGO if j%4 else OILED,"cloth",8,caps=False)


def riddle(m):
    """Tom's flour sieve. Steam-bent 44 cm rim and a dusted horsehair screen."""
    n=28
    wood=colour("895733")
    for j in range(n):
        a,b = j*tau/n,(j+1)*tau/n
        def p(angle,r,h):
            return cos(angle)*r,sin(angle)*r,h
        for radius,face in ((.215,False),(.203,True)):
            pts=[p(a,radius,-.048),p(b,radius,-.048),p(b,radius,.045),p(a,radius,.045)]
            m.face("wood",pts[::-1] if face else pts,m.varied(OAK,.108))
        for z in (-.048,.045):
            pts=[p(a,.215,z),p(b,.215,z),p(b,.203,z),p(a,.203,z)]
            m.face("wood",pts[::-1] if z<0 else pts,m.varied(ASH,.14))
        for z in (-.032,.021):
            m.beam(p(a,.216,z),p(b,.216,z),.004,.012,IRON,"metal")
        if j%4==0:
            m.rod(p(a,.216,.021),p(a,.22,.021),.0041,BRASS,"metal",6)
    m.rod((0,0,-.041),(0,0,-.035),.204,colour("887b64"),"cloth",n)
    for dx in (-.17,-.135,-.1,-.065,-.03,.005,.04,.075,.11,.145,.18):
        w=(.202**2-dx**2)**.5
        m.rod((dx,-w,-.041),(dx,w,-.041),.0019,wood,"cloth",4)
        m.rod((-w,dx,-.041),(w,dx,-.041),.0019,wood,"cloth",4)
    for side in (-1,1):
        for dz in (-.072,.072):
            m.rod((side*.208,0,dz*.49),(side*.266,0,dz),.012,DRIFT,n=8)
            m.rod((side*.254,0,dz),(side*.281,0,dz),.007,BRASS,"metal",7)
        m.rod((side*.266,0,-.079),(side*.266,0,.079),.014,OILED,n=11,smooth=True)
    meal=colour("d7c6a9")
    m.turned(0,0,-.033,[(0,.202),(.011,.189),(.018,.127),(.026,.081),(.029,.031)],meal,"cloth",20)
    for j in range(19):
        x,y=m.rng.uniform(-.135,.135),m.rng.uniform(-.13,.13)
        z=-.009-.012*((x*x+y*y)**.5/.154)
        m.rod((x,y,z-.014),(x+.005,y,z+.004),m.rng.uniform(.005,.011),m.varied(meal,.16),"cloth",5,.004)


def binding(m):
    """Iona's sheaf. A golden-angle scatter fills both ends without a solid core."""
    straw=tuple(map(colour,("947238","b38648","9e803d","b29253","c8a667","aca367","d4b377")))
    husks=tuple(map(colour,("cbab69","c69d58","b7884e","d5bd79","d9bf83")))
    count=71
    for j in range(count):
        a=j*2.39996323
        spread=((j+.68)/count)**.52
        r=spread*m.rng.uniform(.036,.046)
        dy,dz=cos(a),sin(a)
        end=m.rng.uniform(-.389,-.313)
        spike=m.rng.uniform(.315,.439)
        fan=m.rng.uniform(.091,.149)*spread
        cut=m.rng.uniform(.061,.099)*spread
        droop=m.rng.uniform(.011,.09)
        waist=(-.056,dy*r,dz*r)
        base=(end,dy*cut,dz*cut-.011)
        stalk=(.088,dy*r*1.093,dz*r*1.107)
        neck=(spike*.75,dy*fan*.765,dz*fan*.765-.27*droop)
        head=(spike,dy*fan,dz*fan-droop)
        c=m.rng.choice(straw)
        # Fine stem ends remain individually visible in first person. Cut
        # ends have a small bright dark hollow, while uncut stem tips taper.
        w=m.rng.uniform(.0028,.0043)
        m.rod(base,waist,w,c,"cloth",5,w*.81,smooth=True)
        m.rod(waist,stalk,w*.81,c,"cloth",4,w*.8,caps=False,smooth=True)
        m.rod(stalk,neck,w*.8,tint(c,.93),"cloth",4,.00198,caps=False,smooth=True)
        m.rod(neck,head,.002,tint(c,1.08),"cloth",3,.0009,caps=False)
        if j%3:
            m.rod((end-.00076,base[1],base[2]),base,w*.596,tint(c,.385),"cloth",4)
        # The panicle branches at several points. Each carries a drooping,
        # lens-shaped pair of glumes with a pale, split awn.
        n=3 if j%3==0 else 2
        for k in range(n):
            angle=a+k*2.32+m.rng.uniform(-.62,.62)
            fraction=1.-k*m.rng.uniform(.264,.43)
            start=add(neck,mul(sub(head,neck),fraction))
            stem=add(start,(m.rng.uniform(.016,.039),.021*cos(angle),.019*sin(angle)-.016))
            body=add(stem,(.011,.005*cos(angle),-.008))
            tip=add(body,(.016,.005*cos(angle),-.012))
            shade=m.rng.choice(husks)
            m.rod(start,stem,.00142,c,"cloth",3,.001,caps=False)
            m.rod(stem,body,.00123,shade,"cloth",4,.00452,caps=False,smooth=True)
            m.rod(body,tip,.00452,tint(shade,1.12),"cloth",4,.00065,caps=False,smooth=True)
            if (j+k)%3==0:
                m.rod(tip,add(tip,(.019,.005*cos(angle),-.014)),.00072,shade,"cloth",3,.00023,caps=False)
        if j%4==0 and spread>.55:
            # Thin curling flag leaves cross in front of the stems.
            edge=(0.,-.006*dz,.006*dy)
            start=add(stalk,(0.,dy*.008,dz*.008))
            mid=add(neck,(-.072,dy*.032,dz*.032))
            tip=add(neck,(.022,dy*.024,dz*.024-.024))
            for pts in ([add(start,edge),sub(start,edge),sub(mid,edge),add(mid,edge)],
                        [add(mid,edge),sub(mid,edge),tip]):
                m.face("cloth",pts,tint(c,.77))
                m.face("cloth",pts[::-1],tint(c,.608))
    for j in range(4):
        def loop(i):
            a=tau*i/19.
            return -.032+j*.012+.003*sin(a*2.7+j*.298),.045*cos(a),.045*sin(a)
        cord(m,[loop(i) for i in range(19)],.0057,tint(RED,.78+.087*j),reference=X,sides=5,loop=True)
    for sign in (-1,1):
        cord(m,[(0.,.04,.037),(sign*.018,.053,.041),(sign*.052,.064,.013),
                (sign*.057,.058,-.028),(sign*.037,.06,-.111-.026*sign)],.0052,RED,profile=.65,sides=5)
        cord(m,[(.043*sign,.047,.005),(.037*sign,.055,.012),(.022*sign,.058,.021),
                (.011*sign,.054,.03),(.001*sign,.041,.046)],.0032,colour("aa7648"),
             reference=(0.,0.,1.),sides=5)


def library():
    design=Design("Workers",385)
    for key,recipe in (("SoundingStaff",gauge),("Oats",binding),("Riddle",riddle)):
        with_seed=design.mesh("Resident_"+key,False,movable=True)
        if key=="Oats":
            # Preserve the older stream's 563 32-bit draws so a new crop
            # never redistributes the scattered flour on the existing sieve.
            with with_seed.detail(33419,legacy_draws=281):
                recipe(with_seed)
            design.rng.getrandbits(32)
        else:
            recipe(with_seed)
    for i,key in enumerate(("Coverlet","MillersPlaid","TollCheck")):
        quilt(design.mesh("Resident_"+key,False,movable=True),i)
    return design
