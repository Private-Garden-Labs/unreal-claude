"""Fit surveyed cliff scans to sloping ground. All lengths are metres.

A central pivot can hide well inside the terrain while the downhill edge of
a long, nearly flat scan protrudes over empty space. Fit the entire sawn
base, preserving crest heights where the change is modest. The plane is
measured from the scan pivot. Exclude hand-set ledges and stream crossings.
"""
from math import atan, cos, sin, ceil, radians, degrees, hypot

# Each source has a broad trimmed base near local Z=0. Allow a small
# shoulder above that cut where the scan is especially thin.
TRIM={
    "HugeNordicCoastalCliff_01":.096, "HugeNordicCoastalCliff_02":.088,
    "MassiveNordicCoastalCliff_01":.15, "MassiveTundraRockFormation_02":.12,
    "NordicBoulder_01":.073, "NordicBoulder_02":.073, "TundraMossyBoulder_01":.058,
    "MossyRockFace_01":.045,
}


def basis(heading,pitch,roll):
    # Unreal's X points up when pitch is positive. Y points down in a roll.
    cy,sy=cos(radians(heading)),sin(radians(heading))
    cp,sp=cos(radians(pitch)),sin(radians(pitch))
    cr,sr=cos(radians(roll)),sin(radians(roll))
    return ((cp*cy,cp*sy,sp),
            (sr*sp*cy-cr*sy,sr*sp*sy+cr*cy,-sr*cp),
            (-cr*sp*cy-sr*sy,-cr*sp*sy+sr*cy,cr*cp))


def offsets(g,row,profile,step=1.48):
    name,(x,y,z),yaw,p,r,(sx,sy,sz)=row
    u,v,w=basis(yaw,p,r)
    width,breadth,_,_=profile[name]
    a,b,c=sx*width,sy*breadth,sz*TRIM[name]
    nx,ny=max(2,ceil(2*a/step)),max(2,ceil(2*b/step))
    for j in range(ny+1):
        dv=b*(2*j/ny-1.)
        bx=x+v[0]*dv+w[0]*c
        by=y+v[1]*dv+w[1]*c
        bz=z+v[2]*dv+w[2]*c
        for i in range(nx+1):
            du=a*(2*i/nx-1.)
            yield bz+du*u[2]-g(bx+du*u[0],by+du*u[1])


def seat(g,row,profile):
    name,(x,y,z),yaw,p,r,(sx,sy,sz)=row
    width,breadth,height,_=profile[name]
    gain=max(offsets(g,row,profile))
    if gain<-.05:
        return row
    if gain>.22:
        # Keep some natural variation in the seam. The yaw and anchor do
        # not change, even for long scans crossing a stream-side channel.
        u,v,w=basis(yaw,0.,0.)
        def dip(q,d):
            d=max(.45,d*.87)
            return degrees(atan((g(x+d*q[0],y+d*q[1])-g(x-d*q[0],y-d*q[1]))/(2.*d)))
        def clamp(value):
            return max(-26.,min(26.,value))
        pitch=clamp(.24*p+.76*dip(u,width*sx))
        roll=clamp(.24*r-.76*dip(v,breadth*sy))
        fitted=(name,(x,y,z),yaw,pitch,roll,(sx,sy,sz))
        loss=max(offsets(g,fitted,profile))
        if loss<gain:
            gain,p,r=loss,pitch,roll
    # If the valley descends faster than the tilted base, narrow that scan.
    if gain>.30*height*sz:
        factor=max(.63,1.-.33*gain/max(.05,height*sz))
        sx*=factor
        sy*=factor
        gain=max(offsets(g,(name,(x,y,z),yaw,p,r,(sx,sy,sz)),profile))
    # Preserve enough cliff relief. Unbounded vertical stretching can turn
    # talus into thin pinnacles. Reseat after the last scale change.
    depth=min(.298,max(.072,.039*hypot(width*sx,breadth*sy)))
    if gain>.01:
        sz+=min(sz*.36,.84*gain/height)
    dense=abs(p)>=25.9 or abs(r)>=25.9 or gain>1.5
    gain=max(offsets(g,(name,(x,y,z),yaw,p,r,(sx,sy,sz)),profile,step=.33 if dense else .86))
    return name,(x,y,z-max(0.,gain+depth)),yaw,p,r,(sx,sy,sz)


def fitted(g,rows,profile):
    for row in rows:
        yield seat(g,row,profile) if row[0] in TRIM else row


def verify(t):
    import strata,scarps
    report={}
    for area,rows in [("tarn",list(scarps.split(t,strata.lake_talus(t)))),
                      ("hard_faces",list(scarps.walls(t))),
                      ("hills",[r for b in strata.BANDS for r in strata.fault(t,b)])]:
        raw=[row for row in rows if row[0] in TRIM]
        after=list(fitted(t.ground,raw,strata.PROFILE))
        stats={}
        for name,group in (("before",raw),("after",after)):
            results=[max(offsets(t.ground,row,strata.PROFILE,.50)) for row in group]
            stats[name]={"over_25cm":sum(v>.25 for v in results),
                         "over_1m":sum(v>1 for v in results),
                         "max_m":round(max(results),3)}
        stats["reoriented"]=sum(a[3:5]!=b[3:5] for a,b in zip(raw,after))
        stats["total"]=len(raw)
        assert [r[:1]+r[1][:2] for r in raw]==[r[:1]+r[1][:2] for r in after]
        report[area]=dict(stats)
    return report


if __name__=="__main__":
    from landform import Terrain,OUT
    from Water.field import HydroField
    import json
    report=verify(Terrain(HydroField.load(OUT/"Aster.json")))
    print(json.dumps(report,indent=2))
    (OUT/"CliffBeds.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    assert not any(v["after"]["over_25cm"] for v in report.values())
