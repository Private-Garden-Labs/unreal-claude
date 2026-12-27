"""High resolution wheel, doorstep and parcel wear around the working valley.

The coarse metre-grid remains authoritative for walking, route exclusion and
footfalls. These masks capture local variation too small for that grid.
"""
from collections import Counter
from math import ceil,cos,floor,hypot,sin,sqrt
from landform import ramp, saturate, Noise, mix
import basin

SIDE=2048
RES=8
HALF=SIDE//2
# These are traffic itineraries over named road vertices, not extra roads.
HAULS=(("Home0 Fork Lane Hedge Gate West Crown East Cross Mill",.99),
       ("Home0 Fork Wade Flat Ford Shingle Crossing Hazel Rise Hollow Race Stile Cross Plaza Awning Market",.91),
       ("Home1 Kiln Yard Mill Cross Stile Race",.56),
       ("Mill Yard Awning Market",.75),
       ("Mill Yard Kiln Home1",.62))


def pixels(x,y,w,d):
    for j in range(max(-HALF+1,floor((y-d)*RES)),min(HALF-1,ceil((y+d)*RES))+1):
        for i in range(max(-HALF+1,floor((x-w)*RES)),min(HALF-1,ceil((x+w)*RES))+1):
            yield i/RES,j/RES,((j+HALF)*SIDE+i+HALF)*4


def soften(points):
    """Truncate sharp bends without leaving the graded lane."""
    line=[points[0]]
    for (x,y),(a,b),(p,q) in zip(points,points[1:],points[2:]):
        w=min(.38,2./hypot(x-a,y-b))
        d=min(.38,2./hypot(p-a,q-b))
        u,v=w*(x-a),w*(y-b)
        k,l=d*(p-a),d*(q-b)
        for t in (0.,.25,.5,.75,1.):
            line.append((a+u*(1-t)**2+k*t*t,b+v*(1-t)**2+l*t*t))
    return line+[points[-1]]


def draw(t):
    # TGA is on disk in BGRA order. RGB in the material is rims, gravel,
    # door wear. Alpha contains the planted boundaries and furrow direction.
    tex=bytearray(SIDE*SIDE*4)
    noise=Noise(t.seed+4051)
    def mark(i,layer,weight):
        j=i+2-layer
        tex[j]=max(tex[j],round(255*saturate(weight)))
    for index,(line,weight) in enumerate(HAULS):
        points=soften([basin.NODES[s] for s in line.split()])
        for (x,y),(a,b) in zip(points,points[1:]):
            dx,dy=a-x,b-y
            norm=dx*dx+dy*dy
            if norm<.0001:
                continue
            for u,v,i in pixels(.5*(a+x),.5*(y+b),abs(.5*dx)+2,abs(.5*dy)+2):
                k=saturate(((u-x)*dx+(v-y)*dy)/norm)
                dist=hypot(u-x-k*dx,v-y-k*dy)
                if dist>2. or t.wear(u,v)<.12:
                    continue
                track=.65+.074*sin(.628*u+.49*v+index)+.013*sin(2.16*u-3.18*v)
                wobble=noise(.44*u+2.*index,.48*v-7)
                rim=abs(dist-track+.084*wobble)
                dirt=noise(1.48*u,1.33*v)
                mark(i,0,weight*ramp(.227,.035,rim)*(.78+.18*wobble+.28*dirt))
                mark(i,1,weight*ramp(1.76,.81,dist)*(.44+.42*wobble+.36*dirt))
    for cx,cy,c,s,a,b,z,kind in t.parcels.pads:
        d=5.+max(a,b)
        if max(abs(cx),abs(cy))>128.+d:
            continue
        for x,y,i in pixels(cx,cy,d,d):
            u,v=x-cx,y-cy
            p,q=u*c+v*s,v*c-u*s
            fringe=max(abs(p)-a,abs(q)-b)
            if fringe>4.5:
                continue
            n=noise(x*1.52,y*1.18)
            w=noise(x*.65-54.,y*.66)
            path=ramp(1.56,.44,abs(q)+n*.32)*ramp(4.5,2.,abs(-p-a))
            pad=ramp(1.41,.03,fringe+.63*w+.39*n)
            apron=ramp(1.74,.61,abs(fringe-.28)+w*.62+n*.15)
            mark(i,1,(.68+.46*n+.3*w)*max(apron,path))
            mark(i,2,max(path,pad*.88))
    for cx,cy,c,s,a,b in t.parcels.fields:
        for x,y,i in pixels(cx,cy,a+3,b+3):
            u,v=x-cx,y-cy
            p,q=u*c+v*s,v*c-u*s
            fringe=max(abs(p)-a,abs(q)-b)
            if fringe>1.8:
                continue
            dust=noise(x*1.13,y*1.12)
            mark(i,1,ramp(1.33,.18,abs(fringe)+dust*.33)*(.52+.28*dust))
            texture=.58+.34*sin(q*9.41+.38*sin(p*.73)+dust*.39)+.078*dust
            tex[i+3]=round(255*saturate(texture*ramp(-.07,-.76,fringe)))
    return tex


def trace(t):
    buf=draw(t)
    from survey_maps import write
    return write("T_AsterWear",SIDE,4,buf)


if __name__=="__main__":
    from landform import Terrain,OUT
    from Water.field import HydroField
    t=Terrain(HydroField.load(OUT/"Aster.json"))
    buf=draw(t)
    for layer in (2,1,0,3):
        q=Counter(buf[layer::4])
        assert len(q)>120 and q[0]>SIDE*SIDE*.77
        print(layer,sum(v for k,v in q.items() if k>11),max(q))
    assert not any(buf[:SIDE*4]) and not any(buf[-SIDE*4:])
