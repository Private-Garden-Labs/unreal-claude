"""Raised beans, useful herbs and straw. Garden leaves use the existing meadow wind."""
from math import cos, sin, tau, pi
from Hamlet import kitchen, wares
from Hamlet.joinery import (OILED, OAK, DRIFT, SMOKED, HAY, IRON, BRASS, ASH, Z,
                            colour, add, sub, mul, unit, cross, tint)


def trellis(m):
    """A narrow wattle-edged bed. Its outer face is +Y and the wall is behind it."""
    m.box("plain",0,0,.066,2.127,.519,.242,kitchen.SOIL)
    for end in (-1,1):
        m.box("wood",1.076*end,0,.039,.043,.561,.337,m.varied(OILED),.005)
        for j in range(13):
            m.rod(((j-6)*.176,.272*end,-.115),((j-6)*.176,.272*end,.241+m.rng.uniform(-.021,.021)),
                  .017,m.varied(DRIFT),n=6)
        for row in range(9):
            def point(i):
                return (i-12)*.088,end*(.272+.024*cos(pi*i/2+row*pi)),row*.029-.033
            for i in range(24):
                m.rod(point(i),point(i+1),.012,m.varied(OAK),n=5,caps=False)
    m.rod((-1.15,.011,1.79),(1.142,-.02,1.79),.022,DRIFT,n=8)
    pale=tuple(map(colour,("d85a32","a93218","c72c25","da4924")))
    for j in range(6):
        x=(j-2.5)*.367
        for sign in (-1,1):
            bottom=(x+.02*sign,sign*.166,.087)
            high=(x,.016*sign,1.942+m.rng.uniform(-.073,.099))
            m.rod(bottom,high,.017,m.varied(ASH),n=8,r2=.009)
            # Vines find the canes at different heights and wind around them.
            height=m.rng.uniform(.462,1.054)
            if j==2 and sign>0:
                height=1.096
            def tip(f):
                t=f*22.87+j
                return add(add(bottom,mul(sub(high,bottom),height*f)),(.029*cos(t),.029*sin(t),0))
            count=round(height*16)
            for k in range(count):
                f=(k+1)/count
                a,b=tip(k/count),tip(f)
                weight=.047*f
                m.rod(a,b,.0045,(*kitchen.GREEN[0],weight),"meadow",4,caps=False)
                if k%4==1:
                    continue
                angle=sign*(k*2.39+j)
                c=add(b,(.071*cos(angle),.071*sin(angle),.043))
                m.rod(b,c,.0036,(*kitchen.GREEN[2],weight),"meadow",4,caps=False)
                leaf_tone=m.rng.choice(kitchen.GREEN)
                for leaf in (-1,0,1):
                    kitchen.leaf(m,c,angle+leaf*1.214,m.rng.uniform(.093,.156),leaf_tone,.442,
                                 m.rng.uniform(-.49,.31),weight+.072)
                if f>.23 and m.rng.random()<.297:
                    for side in (-1,1):
                        bud=add(c,(side*.021,.017,-.015))
                        kitchen.blossom(m,bud,.024,m.rng.choice(pale),.127)
                    if m.rng.random()<.63:
                        u=add(c,(.016,.031*sign,-.078))
                        v=add(u,(.033,-.005*sign,-.069))
                        m.rod(c,u,.005,(*kitchen.GREEN[1],.11),"meadow",5,.013)
                        m.rod(u,v,.013,(*kitchen.GREEN[5],.11),"meadow",5,.002)
        for h in (1.768,1.788,1.809):
            m.rod((x,0,h),(x,0,h+.016),.047,SMOKED,n=8,caps=False)
    for j in range(9):
        x=(j-4)*.231
        for k in range(5):
            kitchen.leaf(m,(x,.209,.179),tau*k/5+j,.148,m.rng.choice(kitchen.GREEN),.207,
                         m.rng.uniform(.32,.68),.086)


def basket(m):
    """Four fibre cords and a bent iron hook under the porch beam."""
    def link(k):
        a=k*tau/12
        return 0,.048*cos(a),-.061+.048*sin(a)
    for k in range(12):
        m.rod(link(k),link(k+1),.008,IRON,"metal",6,caps=False)
    m.rod((0,0,.037),(0,0,-.021),.012,IRON,"metal",9)
    wares.basket(m,z=-.824,s=.9,c=OAK)
    for k in range(4):
        angle=tau*k/4+.785
        anchor=(.213*cos(angle),.213*sin(angle),-.614)
        m.rod(link(9),anchor,.006,colour("a08661"),"cloth",6)
    m.rod((0,0,-.649),(0,0,-.615),.214,kitchen.SOIL,"plain",18)
    palette=tuple(map(colour,("8e3441","ac3341","be5255","dd9983")))
    for k in range(17):
        angle=k*2.399
        r=.169*(k/16)**.5
        kitchen.shoot(m,(r*cos(angle),r*sin(angle),-.616),
                      m.rng.uniform(.122,.273),None if k%3==1 else m.rng.choice(palette))
    for k in range(9):
        angle=k*tau/9
        length=m.rng.uniform(.129,.312)
        old=(.167*cos(angle),.167*sin(angle),-.598)
        for j in range(7):
            f=(j+1)/7
            t=angle+.112*sin(3.76*f+k)
            r=.202+.083*sin(f*1.94)
            p=(r*cos(t),r*sin(t),-.571-length*f**1.89)
            m.rod(old,p,.003,(*kitchen.GREEN[4],f*.14),"meadow",4,caps=False)
            kitchen.leaf(m,p,angle+(.927 if j%2 else -.951),.084,m.rng.choice(kitchen.GREEN),
                         .41,-.462,.02+.12*f)
            old=p


def can(m):
    """Galvanised watering can with perforated rose, bail and curved side handle."""
    zinc=colour("6a7b71")
    m.rod((0,0,0),(0,0,.278),.132,zinc,"metal",20,.149)
    for h,r in ((.009,.139),(.059,.139),(.258,.154),(.277,.154)):
        m.rod((0,0,h),(0,0,h+.007),r,IRON,"metal",20,caps=False)
    m.rod((.052,0,.277),(.052,0,.283),.078,colour("192729"),"plain",16)
    for k in range(11):
        def loop(i):
            t=pi*i/11
            return .014,.143*cos(t),.244+.216*sin(t)
        def ear(i):
            t=pi*i/11
            return .137+.075*sin(t),0,.157+.083*cos(t)
        m.rod(loop(k),loop(k+1),.01,zinc,"metal",6)
        m.rod(ear(k),ear(k+1),.011,zinc,"metal",6)
    start=(-.39,0,.307)
    end=(-.421,0,.344)
    m.rod((-.108,0,.064),start,.039,zinc,"metal",13,.019)
    m.rod((-.142,0,.248),(-.303,0,.21),.007,IRON,"metal",7)
    m.rod(start,end,.018,BRASS,"metal",16,.059)
    axis=unit(sub(end,start))
    across=cross(axis,(0,1.,0.))
    for k in range(12):
        p=add(end,add(mul(across,.036*sin(k*tau/12)),(0,.036*cos(k*tau/12),0)))
        m.rod(p,add(p,mul(axis,.001)),.0038,IRON,"metal",5)


def herbs(m):
    """Potted sage, flowering chives and a well-used watering can."""
    for x,y,s,tone in ((-.477,-.042,1.04,"843e2a"),(-.122,.087,.812,"a96843"),(.146,-.113,.707,"814837")):
        m.turned(x,y,0.,[(s*h,s*r) for h,r in ((-.066,.12),(.018,.127),(.211,.17),
                 (.225,.184),(.257,.184),(.262,.161))],colour(tone),n=18)
        m.rod((x,y,.258*s),(x,y,.263*s),.159*s,kitchen.SOIL,"plain",18)
        for k in range(12):
            t=k*2.399
            r=.134*s*(k/12)**.5
            kitchen.shoot(m,(x+r*cos(t),y+r*sin(t),.261*s),
                          m.rng.uniform(.124,.256)*s,None if x<-.2 or k%2 else m.rng.choice(kitchen.BLUES))
    with m.frame((.493,.093,-.012),-151.):
        can(m)


def sheaves(m):
    """Three stooks. Heads, cut ends and binders spread away from the narrow waist."""
    straw=tuple(map(colour,("936334","b28142","97733d","b29253","c8a667")))
    for i,(x,y) in enumerate(((-.331,-.061),(.318,-.06),(.003,.149))):
        for k in range(27):
            angle=tau*k/27
            r=m.rng.uniform(.108,.203)
            dx,dy=cos(angle),sin(angle)
            top=m.rng.uniform(.858,1.243)+.066*i
            tinting=m.rng.choice(straw)
            base=(x+dx*r,y+dy*r,-.054)
            waist=(x*.87+dx*.082,y+dy*.082-.04,.416)
            ear=(x*.671+dx*.14,y+dy*.14-.08,top)
            m.rod(base,waist,.017,tinting,"cloth",5,.007,caps=False)
            m.rod(waist,ear,.007,tinting,"cloth",4,.005,caps=False)
            spike=add(ear,(.042*dx,.042*dy,.114))
            m.rod(ear,spike,.018,tint(tinting,1.21),"cloth",6,.005)
            if k%3==0:
                m.rod(spike,add(spike,(.029*dx,.029*dy,.058)),.004,tinting,"cloth",4,.001,caps=False)
        for j in range(3):
            p=(x*.87,y-.04,.389+j*.018)
            m.rod(p,add(p,(0,0,.019)),.097,OILED,n=11,caps=False)
