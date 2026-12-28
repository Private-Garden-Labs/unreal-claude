"""Reconstruct spring contacts from an independent gameplay LOD0 export.

The game checks the active material and its compiled displacement path.
Here the vertex attributes come from its built render buffers, in their
actual platform precision. The baked survey supplies identities, index
correspondence and the local receiving planes. No editor APIs are used.
"""

import csv
import hashlib
import math
from itertools import product


ROOT = "/Game/Vale/Water/"
CURTAIN = ROOT+"M_BrokenWater.M_BrokenWater"
HEADWATER = ROOT+"Springs/M_Headwater.M_Headwater"
STRIDES = (12,12,12,5,5,5,5)
STEPS,ROWS = 19,26


def _read(path,material):
    sites = {}
    with path.open(encoding="utf-8-sig",newline="") as stream:
        rows = csv.reader(stream)
        version = next(rows,[])
        if (len(version)!=4 or version[0]!="version" or version[1] not in ("1","2")
                or (version[1]=="1" and material==HEADWATER)):
            raise ValueError(f"Unknown spring buffer format {path}")
        lift,span = map(float,version[2:])
        for row in rows:
            if len(row)!=15 or row[0]!="site" or row[2]!=material:
                raise ValueError(f"Expected active {material} on every source")
            mesh = row[1].split(".")[0]
            if mesh in sites:
                raise ValueError(f"Duplicate spring geometry {mesh}")
            count,vertices = int(row[3]),int(row[4])
            if not (0<count<100000 and 0<vertices<100000):
                raise ValueError("Invalid source buffer size")
            x,y,z,yaw,pitch,roll,sx,sy,sz,error = map(float,row[5:])
            if not (all(math.isfinite(q) for q in (x,y,z,yaw,pitch,roll,sx,sy,sz,error))
                    and abs(pitch)+abs(roll)<.005 and math.dist((sx,sy,sz),(1.,1.,1.))<.0001
                    and 0.<=error<=.05):
                raise ValueError(f"Spring transform or gauge drift at {mesh}")
            data = []
            for _ in range(vertices):
                point = next(rows,[])
                if len(point)!=(10 if version[1]=="2" else 9) or point[0]!="v":
                    raise ValueError(f"Incomplete LOD0 stream at {mesh}")
                a,b,c,u,v = map(float,point[1:6])
                tint = tuple(int(q)/255. for q in point[6:])
                if not (all(math.isfinite(q) for q in (a,b,c,u,v)) and min(tint)>=0. and max(tint)<=1.):
                    raise ValueError(f"Invalid source attribute at {mesh}")
                data.append((a*.01,b*.01,c*.01,u,v,*tint))
            sites[mesh] = dict(origin=(x*.01,y*.01,(z-lift)*.01),yaw=yaw,vertices=data,
                               error_cm=error,triangles=count)
    if not (math.isfinite(lift) and math.isfinite(span) and sites):
        raise ValueError(f"Missing spring or gauge values in {path}")
    return sites,lift,span


def _match(original,data):
    """Reassociate the cooked vertices after cache optimisation and UV splits."""
    def key(point):
        return tuple(round(q*1.e5) for q in point[:3])
    cells = {}
    for i,point in enumerate(original):
        cells.setdefault(key(point),[]).append(i)
    order = [None]*len(original)
    xyz = uv = colours = 0.
    for p in data:
        k = key(p)
        options = cells.get(k)
        if not options:
            options = [i for q in product(*(range(v-1,v+2) for v in k)) for i in cells.get(q,())]
        if not options:
            raise ValueError(f"Unknown LOD0 vertex at {p[:3]}")
        i = min(options,key=lambda j:math.dist(original[j][:3],p[:3]))
        q = original[i]
        xyz = max(xyz,math.dist(p[:3],q[:3]))
        uv = max(uv,*(abs(a-b)/max(1.,abs(b)) for a,b in zip(p[3:5],q[3:5])))
        colours = max(colours,*(abs(a-b) for a,b in zip(p[5:],q[5:])))
        order[i] = p
    if None in order or xyz>.00001 or uv>.001 or colours>1.01/255.:
        raise ValueError(f"LOD0 mismatch, missing {order.count(None)}, XYZ {xyz}, UV {uv}, colour {colours}")
    return order,dict(vertices=len(data),matched=len(order),max_position_mm=round(1000.*xyz,5),
                      max_relative_uv=round(uv,7),max_colour_bytes=round(colours*255.,3))


def _project(record,site,frame):
    original = record["vertices"]
    points,stats = _match(original,frame["vertices"])
    if "skylight_byte" in site:
        sky = site["skylight_byte"]
        if not (0<=sky<=255 and all(len(q)==9 and round(q[8]*255.)==sky for q in points)):
            raise ValueError(f"Sky exposure changed on {site['mesh']}")
        stats["skylight_byte"] = sky
    yaw = math.radians(frame["yaw"])
    x,y,z = frame["origin"]
    c,s = math.cos(yaw),math.sin(yaw)

    def world(p):
        return (x+p[0]*c-p[1]*s,y+p[0]*s+p[1]*c,z+p[2])

    def motion(p,clock):
        a,b,h = world(p)
        # World-space falling branch shared with M_BrokenWater. Consume the native
        # UV and colour values rather than recreating them from the recipe.
        phase = p[3]*5.7+(p[4]-clock)*12.2
        strength = min(1.,1.9*p[6])*(.84+.56*p[7])
        a += strength*.087*(math.sin(phase)+.38*math.cos(phase*2.7+p[3]))
        b += strength*.079*math.cos(phase*.48)
        h += strength*.03*math.sin(2.*phase)
        return a,b,h

    origin_error = math.dist(frame["origin"],site["origin"])
    if (frame["triangles"]!=site["triangles"] or origin_error>.0005
            or abs((frame["yaw"]-site["yaw"]+180.)%360.-180.)>.005):
        raise ValueError(f"Source root, yaw or triangle count changed at {site['mesh']}")
    if (sum(STRIDES)!=site["landings"] or len(record["planes"])!=site["landings"]
            or len(points)<ROWS*sum(STRIDES)+19*27):
        raise ValueError("Incomplete source columns")
    static,animated,foam,starts = [],[],[],[]
    start = 0
    for stride in STRIDES:
        for col in range(stride):
            root = points[start+col]
            if root[5] or root[6]:
                raise ValueError("A jet root behind the rock has active opacity or displacement")
            starts.append(root[:3])
            anchor = record["landings"][len(static)]
            normal = record["planes"][len(static)]
            static.append(world(points[start+col+(STEPS+4)*stride]))
            segment = [points[start+col+k*stride] for k in range(STEPS,ROWS)]
            if any(row[4]<-15. for row in segment):
                raise ValueError("Incorrect shader branch at a jet landing")
            for clock in range(24):
                last = None
                for p in segment:
                    pos = motion(p,clock*.113)
                    height = sum((a-b)*n for a,b,n in zip(pos,anchor,normal))
                    if last is not None and prior>0.>=height:
                        w = prior/(prior-height)
                        animated.append(tuple(a+w*(b-a) for a,b in zip(last,pos)))
                        break
                    last,prior = pos,height
                else:
                    raise ValueError(f"Deformed LOD0 jet misses its receiver at phase {clock}")
        start += stride*ROWS
    for i in range(start,start+19*27):
        p = points[i]
        if not -31.<=p[4]<-15.:
            raise ValueError("Incorrect shader branch at a spring contact")
        if original[i][5]>=.10:
            a,b,h = world(p)
            along = (p[4]+24.)/1.62
            bias = .009+p[5]*(.014+.025*math.exp(-(along*6.)**2))
            foam.append((a,b,h-bias))
    for p in points[start+19*27:]:
        if not -63.<=p[4]<-47. or (p[6]*9.761)%1.>.15:
            raise ValueError("Unexpected spray branch or launch speed")
    samples = dict(landings=static,swept=animated,contacts=foam)
    errors = {}
    for kind,actual in samples.items():
        target = record[kind]
        if len(actual)!=len(target) or not actual:
            raise ValueError(f"Missing {kind} in the source projection")
        errors[kind] = round(max(math.dist(a,b) for a,b in zip(actual,target))*1000.,4)
    if max(errors.values())>4.:
        raise ValueError(f"Cooked contact drift exceeds 4 mm {errors}")
    return samples,dict(stats,starts_m=starts,root_error_mm=round(origin_error*1000.,4),
                        gauge_error_mm=frame["error_cm"]*10.,worst_contact_mm=errors)


def replay(path,record,lift):
    plan = record["plan"]
    material = CURTAIN if "material" not in plan else HEADWATER
    if material==HEADWATER and (plan["material"]!="Springs/M_Headwater" or
                              any("skylight_byte" not in site for site in plan["sites"].values())):
        raise ValueError("Unexpected spring exposure contract")
    sources,lift_cm,span = _read(path,material)
    if abs(lift*100.-lift_cm)>.01 or abs((plan["high"]-plan["low"])*100.-span)>.01:
        raise ValueError("The WaterInfo and spring gauge captures disagree")
    points,details = {},{}
    for key,site in plan["sites"].items():
        mesh = ROOT+site["mesh"]
        if mesh not in sources:
            raise ValueError(f"Missing built spring geometry {mesh}")
        points[key],details[key] = _project(record["samples"][key],site,sources.pop(mesh))
    if sources:
        raise ValueError(f"Unexpected source buffers {sorted(sources)}")
    return dict(plan=plan,samples=points),dict(sites=details,material=material,
               lift_cm=lift_cm,sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def throats(geometry,plan,field,cleft):
    """Project motionless root rows through the saved headwall at 2 cm steps.

    The region verification measures the transformed corners on the loaded
    Nanite instances. The rock triangles here come from that same recipe.
    This tests the source connection, separate from gameplay blocking.
    """
    from Headwaters import jumble,section
    if not 0.<=cleft["worst_corner_mm"]<=3.:
        raise ValueError("Invalid headwall instance transforms")
    gauges = range(round(plan["low"]*100),round(plan["high"]*100)+1,2)
    findings,report = [],{}
    for key,site in geometry["sites"].items():
        s = jumble.springs.socket(field,key)
        matches = plan["sites"][key]
        rows = jumble.layout(s)
        declared = cleft["rivers"][key]
        if (len(rows)!=declared["pieces"] or rows[0].role!="source" or declared["unsupported"]
                or math.dist(s.lip,matches["lip"])>.001 or math.dist(s.origin,matches["origin"])>.001
                or math.dist(section.throat(s,rows),declared["back_at_lip_m"])>.001):
            raise ValueError(f"{key} source survey differs from the available rock recipe")
        roots = site["starts_m"]
        if not roots or len(roots)!=matches["landings"]:
            raise ValueError(f"{key} root row is incomplete")
        rays = [(u,(v,w+cm*.01)) for u,v,w in roots for cm in gauges]
        front = section.section(rows[0],list({p for _,p in rays}))
        overlap,outer = min((front[p]-u,i) for i,(u,p) in enumerate(rays))
        opening,inner = min((s.lip_u-front[p],i) for i,(_,p) in enumerate(rays))
        def worst(index):
            column,step = divmod(index,len(gauges))
            _,p = rays[index]
            return dict(column=column+1,lift_cm=gauges[step],
                        face_xyz_m=[round(q,4) for q in s.xyz(front[p],*p)])
        if overlap<=.008 or opening<=.008:
            at = worst(outer if overlap<opening else inner)
            findings.append(f"{key} gap or buried lip at column {at['column']} lift {at['lift_cm']} cm")
        report[key] = dict(columns=len(roots),gauges=len(gauges),rays=len(rays),
                           min_overlap_m=round(overlap,4),min_opening_m=round(opening,4),
                           least_overlap=worst(outer),least_opening=worst(inner))
    return dict(sites=report,findings=findings)
