"""Regional surface weights and north-up hillshade from the exact authored ground."""
from hashlib import sha256
from math import hypot, sin
from struct import pack
import json

import basin
from landform import Noise, OUT, mix, meadows, ramp, saturate

SIDE = 1024


def write(name,side,channels,data):
    target = OUT / "Inputs" / (name+".tga")
    target.parent.mkdir(exist_ok=True,parents=True)
    pixels = pack("<BBBHHBHHHHBB",0,0,2,0,0,0,0,0,side,side,channels*8,32+(8 if channels==4 else 0))+data
    target.write_bytes(pixels)
    return dict(name=name,side=side,file=str(target),sha256=sha256(pixels).hexdigest())


def materials(t,name="T_AsterFloor"):
    """Linear RGBA. Tread, forest litter, exposed stone, shore retention."""
    from Biomes.hillside import Hillside
    from Biomes.moor import Moorland
    hills = Hillside(t.region({}))
    moor = Moorland(hills)
    half=SIDE//2
    data = bytearray(SIDE*SIDE*4)
    h,r,s,b,d = t.ground.data,t.wear.data,t.level.data,t.bank.data,t.space.data
    w = t.ground.w
    colour = Noise(t.seed+615)
    for x,y,k in t.ground.rect(-t.half,-t.half,t.half,t.half):
        gradient = .5*hypot(h[min(len(h)-1,k+1)]-h[max(0,k-1)],
                           h[min(len(h)-1,k+w)]-h[max(0,k-w)])
        grade = ramp(.21,.77,gradient)
        bank = b[k]
        head = h[k]-s[k]
        fine = colour(x*.21,y*.23)
        broad = colour(x*.047,y*.05)
        # Thalweg gravel, variable margins, low angle fields and road shoulders.
        reach = ramp(3.1,-.18,bank+.82*fine+1.6*broad)
        cliff = max(grade,ramp(92.,184.,h[k]+22.*broad)) * (.88+.12*fine)
        exposed = max(cliff,reach*.92)
        wet = ramp(7.5,1.3,bank)*ramp(1.13,-.37,head+.11*fine)
        stand = ramp(.21,.87,.61+.43*broad+.13*fine+.09*sin(.12*x+.045*y))
        litter = (.23+.71*stand+.06*fine)*(1.-.94*meadows(x,y))*ramp(.08,4.1,d[k])
        exposed,litter = hills.surface(x,y,h[k],gradient,bank,d[k],exposed,litter)
        exposed,litter = moor.surface(x,y,h[k],gradient,bank,d[k],exposed,litter)
        tilled = t.parcels.crop(x,y)
        dirt = max(r[k],.95*tilled)
        i = ((y+half)*SIDE+x+half)*4
        data[i] = round(255*saturate(exposed))
        data[i+1] = round(255*saturate(litter))
        data[i+2] = round(255*saturate(dirt))
        data[i+3] = round(255*saturate(wet))
    # Fill the border with repeated edge pixels for distant mip levels.
    lo,hi = half-t.half,half+t.half
    for j in range(lo,hi+1):
        a,b = (j*SIDE)*4, (j*SIDE+hi)*4
        data[a:a+lo*4] = data[a+lo*4:a+lo*4+4]*lo
        data[b+4:a+SIDE*4] = data[b:b+4]*(SIDE-1-hi)
    width = 4*SIDE
    data[:lo*width] = data[lo*width:(lo+1)*width]*lo
    data[(hi+1)*width:] = data[hi*width:(hi+1)*width]*(SIDE-hi-1)
    return write(name,SIDE,4,data)


def survey(t):
    """Map orientation matches the Slate atlas. No user-interface lettering baked in."""
    w = t.ground.w
    h,r,b,s = t.ground.data,t.wear.data,t.bank.data,t.level.data
    pattern = Noise(21037)
    data = bytearray(w*w*3)
    for x,y,k in t.ground.rect(-t.half,-t.half,t.half,t.half):
        z=h[k]
        d=b[k]
        gx = (h[min(len(h)-1,k+1)]-h[max(0,k-1)])*.5 if abs(x)<t.half else 0.
        gy = (h[min(len(h)-1,k+w)]-h[max(0,k-w)])*.5 if abs(y)<t.half else 0.
        slope=hypot(gx,gy)
        light=(.83-.46*gx+.42*gy)/(1.+slope*slope)**.5
        grain = pattern(x*.32,y*.33)
        openland = meadows(x,y)
        forest = ramp(.2,.82,.62+.51*pattern(x*.042,y*.044)+.19*grain)
        upland = ramp(28.,144.,z+.92*grain)
        paper = (175.+35*openland,174.+23.*openland,135.+15*openland)
        trees = (77.,119.,94.)
        rock = (179.,158.,129.)
        contour = (z+2.7)%10
        contour = ramp(.55,.02,min(contour,10-contour)) * ramp(.04,.31,slope)
        if d<-.09 and z<s[k]-.005:
            amt = ramp(-.05,-14.,d)
            colour = (97-34*amt,166-47*amt,172-31*amt)
            shade = 1.+grain*.03
        else:
            amount = forest*(1.-openland)*ramp(155.,88.,z)
            edge = max(ramp(.71,.03,d),ramp(.4,1.12,slope)*.3)
            colour = tuple(mix(mix(mix(a,c,amount),rock[i],upland), (225.,213.,172.)[i],edge*.84)
                           for i,(a,c) in enumerate(zip(paper,trees)))
            shade = .64+.45*light+.042*grain-.14*contour
            if t.parcels.crop(x,y)>.4:
                colour = (195.+10.*sin(x*1.6),166.,91.)
        route = max(r[k],1. if any(abs(x-u)<1.9 and abs(y-v)<l for u,v,l in ((38,-.6,10),(-27,-4,9))) else 0.)
        j = ((t.half-x)*w+t.half+y)*3
        for i in range(3):
            data[j+2-i] = int(max(0,min(255,mix(colour[i]*shade,(247,227,181)[i],route))))
    for cx,cy,c,s,a,b,z,kind in t.parcels.pads:
        for x,y,k in t.ground.rect(cx-9,cy-9,cx+9,cy+9):
            u,v = x-cx,y-cy
            edge = min(a-abs(u*c+v*s),b-abs(v*c-u*s))
            if edge<-.33:
                continue
            j = ((t.half-x)*w+t.half+y)*3
            data[j:j+3] = bytes((70,106,148) if edge>.58 else (42,62,69))
    return write("T_AsterSurvey",w,3,data)


def generate(terrain):
    import wear
    info=dict(texture=materials(terrain),survey=survey(terrain),wear=wear.trace(terrain))
    (OUT/"Inputs"/"maps.json").write_text(json.dumps(info,indent=1))
    return info


if __name__=="__main__":
    from landform import Terrain
    from Water.field import HydroField
    print(generate(Terrain(HydroField.load(OUT/"Aster.json"))))
