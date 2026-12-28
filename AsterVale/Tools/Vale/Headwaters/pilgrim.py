"""Follow the bed upstream from the old forest path.

The low rise across Greywood is cut into a saddle. The plankway then crosses
an existing Water station. Higher up there are no embankments. The path
follows the water margin, picking through the existing gravel and scree.
"""
from math import atan2,cos,dist,hypot,sin
from landform import ramp,mix

MARK=(3.,-166.)
RIVER="River_Greywash"
DECK=.561
SPAN=8.98
WIDTH=1.19
SADDLE=((14.,-130.,20.726),(13.1,-135.,22.09),(14.8,-140.8,24.38),
        (11.4,-144.35,25.81),(5.4,-145.9,25.55),(-.83,-148.56,24.1),
        (-3.81,-152.,22.49),(-.91,-155.64,20.79),(2.47,-157.81,19.41))


def frame(line,i):
    a,b=line[max(0,i-1)],line[min(len(line)-1,i+1)]
    return atan2(b[1]-a[1],b[0]-a[0])


def crossing(t):
    line=t.water.stations["rivers"][RIVER]
    i=min(range(len(line)),key=lambda j:dist(line[j][:2],MARK))
    x,y,z,r=line[i][:4]
    a=frame(line,i)
    if dist((x,y),MARK)>3.5 or r+.94>SPAN*.5:
        raise ValueError(f"Relocate the forest crossing. The channel moved to {(x,y)}")
    return i,(x,y,z+DECK),a


def approaches(t):
    i,(x,y,z),a=crossing(t)
    v=sin(a)*SPAN*.5
    w=cos(a)*SPAN*.5
    near=(x+v,y-w,z)
    far=(x-v,y+w,z)
    return [*SADDLE,near],[near,far]


def ledge(t):
    """Walking line in downstream order reversed. Leave the bed unmodified."""
    line=t.water.stations["rivers"][RIVER]
    i,_,a=crossing(t)
    for j in range(i-1,2,-1):
        a=frame(line,j)
        x,y,z,r=line[j][:4]
        distance=r+.88+.12*sin(j*.086)+.08*cos(j*.163)
        # Come off the end of the boards and turn uphill on the shingle.
        distance=mix(distance,SPAN*.5,ramp(4.,0.,i-j))
        x-=distance*sin(a)
        y+=distance*cos(a)
        yield x,y,t.ground(x,y)


def clear(t,line,width,wear,*,grade=False):
    terrain=t.ground
    targets={}
    for (x,y,z),(u,v,w) in zip(line,line[1:]):
        p,q=u-x,v-y
        d=p*p+q*q
        if d<.0001:
            continue
        edge=7.6 if grade else width+2.6
        for a,b,k in terrain.rect(min(x,u)-edge,min(y,v)-edge,max(x,u)+edge,max(y,v)+edge):
            f=max(0.,min(1.,((a-x)*p+(b-y)*q)/d))
            r=hypot(a-x-p*f,b-y-q*f)
            if r>edge:
                continue
            t.space.data[k]=min(t.space.data[k],r-width-.23)
            if wear:
                tread=wear*ramp(width+.56,width-.44,r+.095*sin(a*1.54+b*1.83))
                if not grade:
                    # Faint marks between the loose gravel, dwindling near the head.
                    tread*=ramp(.3,.89,t.bank.data[k])*(.55+.33*sin(b*.55+a*.06))
                t.wear.data[k]=max(t.wear.data[k],tread)
            if not grade:
                continue
            power=ramp(edge,width+.76,r)*ramp(.15,1.34,t.bank.data[k])
            if not power:
                continue
            weight=power/(r*r+.24)**2
            old,total,worst=targets.get(k,(0.,0.,0.))
            targets[k]=(old+weight*(mix(z,w,f)+.027*min(1.,r/width)**2),total+weight,max(worst,power))
    for k,(g,q,a) in targets.items():
        terrain.data[k]=mix(terrain.data[k],g/q,a)


def fit(t):
    if RIVER not in getattr(t.water,"stations",{}).get("rivers",{}) or t.half<329:
        return
    approach,deck=approaches(t)
    clear(t,approach,.78,.85,grade=True)
    clear(t,deck,WIDTH*.5+.25,0.)
    clear(t,list(ledge(t)),.54,.34)
    # This route ends at the far bank on the survey. Follow the sound of
    # water to find the remainder. No sand or roads on the wet bend.
    t.paths.extend([(.78,approach,False),(WIDTH*.5,deck,True)])
