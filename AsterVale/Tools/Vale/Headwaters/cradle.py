"""Bend iron straps around the actual bark section of a fallen tree.

The deck runs along its own Y axis. The copied spruce points in local X
before the quarter turn in boarding.plan. All coordinates here are metres.
"""
from hashlib import sha256
from math import hypot
from statistics import median
import json

STATIONS=(0,5,12,17,23,31,37,41)
KEY="ValeCradles"


def chain(profile):
    # A taut strap follows the convex underside, spanning hollows in the
    # bark. Do not bend around a detached twig or a lone noisy sample.
    clusters=[]
    for x,z in sorted(profile):
        if not clusters or x-clusters[-1][-1][0]>.026:
            clusters.append([])
        clusters[-1].append((x,z))
    base=max(clusters,key=lambda c:len(c),default=[])
    if len(base)<6 or max(abs(x) for x,z in base)>.48:
        raise ValueError(f"No measurable trunk at a strap. {len(base)} useful samples")
    reach=max(.27,.036+max(abs(x) for x,z in base))
    points=[(-reach,-.165),*[(x,z-.003) for x,z in base],(reach,-.165)]
    hull=[]
    for p in points:
        while len(hull)>=2:
            a,b=hull[-2:]
            cross=(b[0]-a[0])*(p[1]-a[1])-(p[0]-a[0])*(b[1]-a[1])
            if cross>.0000001:
                break
            hull.pop()
        hull.append(p)
    if len(hull)<3 or min(z for x,z in hull)>-.25:
        raise ValueError("There is no bark underneath the deck")
    return hull


def profiles(cast,span):
    result={}
    for i in STATIONS:
        y=(i+.5)*(span/42.)-span*.5
        points=[]
        for j in range(-46,47):
            x=.01*j
            # The central surface and both sides of the iron band.
            samples=[cast(x,y+dy) for dy in (-.023,0.,.023)]
            values=[z for z in samples if z is not None and -.76<z<-.15]
            if len(values)>=2:
                points.append((x,round(median(values),4)))
        try:
            result[i]=chain(points)
        except ValueError as err:
            raise ValueError(f"Plank {i+1}, station {y:.2f} m. {err}") from err
    return result


def survey(tree,pivot,scale,span):
    import unreal as u
    mesh,state=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(
        tree,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    if "SUCCESS" not in str(state).upper():
        raise ValueError(f"Unreadable tree for plankway {tree.get_path_name()}")
    space=u.GeometryScript_MeshSpatial
    mesh,tree_index=space.build_bvh_for_mesh(mesh)
    options=u.GeometryScriptSpatialQueryOptions()
    def cast(x,y):
        start=u.Vector(100.*(y-pivot[1])/scale[0],100.*(pivot[0]-x)/scale[1],-100.)
        _,hit,_=space.find_nearest_ray_intersection_with_mesh(
            mesh,tree_index,start,u.Vector(0.,0.,1.),options)
        return pivot[2]+scale[2]*hit.hit_position.z*.01 if hit.hit else None
    return profiles(cast,span)


def evidence(sections):
    digest=sha256(json.dumps(sections,sort_keys=True).encode()).hexdigest()
    lows=[-min(p[1] for p in s) for s in sections.values()]
    return dict(sha256=digest,bindings=len(lows),min_drop=round(min(lows),4),max_drop=round(max(lows),4),
                samples_per_band=93*3)


def iron(m,section,y,metal):
    for (a,b),(c,d) in zip(section,section[1:]):
        length=hypot(a-c,b-d)
        x,z=(c-a)/length,(d-b)/length
        # Always keep the broad side of the iron parallel to the log.
        m.block("metal",((a+c)*.5,y,(b+d)*.5),((x,0.,z),(0.,1.,0.),(-z,0.,x)),
                (length+.006,.074,.014),metal)
    for x,z in (section[0],section[-1]):
        m.rod((x,y-.062,z),(x,y+.062,z),.014,metal,"metal",9)
