"""Art-directed fault lines and weathered rock finishes on the regional survey.

Strike is the direction along an exposed stratum. Each seam is anchored by metres
in the terrain survey. Reject pieces that could intersect a planned route, the
spline bank or a building, including the full footprint of the source scan.
"""
from collections import defaultdict, Counter
from math import atan2, cos, degrees, floor, hypot, radians, sin
from random import Random
from landform import OUT, ramp
import json
import basin

# Anchor, length along strike and relative uplift. Short, wet exposures frame
# the approach. High dry ones continue the bedding into the skyline.
BANDS=(
    (51,-189,65,.66),(74,-225,42,.61),(107,-151,41,.82),(138,-154,46,.57),
    (186,-177,77,1.05),(254,-169,95,.78),(262,-266,72,1.15),
    (345,-238,116,1.19),(411,-305,148,1.11),(408,-64,85,.86),
    (-28,-225,104,.87),(-72,-187,64,.53),(-130,-193,81,.69),
    (-146,-288,108,1.13),(-239,-262,49,.55),(-265,-343,84,.81),
    (-289,-149,42,.39),(-334,-187,58,.66),(-361,-211,62,.6),
    (4,150,46,.45),(88,198,70,.69),(132,121,55,.81),
    (178,66,33,.73),(223,108,67,.85),(257,150,74,.86),
    (328,70,111,1.04),(354,198,64,1.13),(392,3,101,1.12),
    (-39,157,63,.54),(-119,195,81,.96),(-168,259,94,.85),
    (-209,216,83,.92),(-262,175,53,.54),(-301,204,62,.63),
    # Patchy ledges above Greywood, Snipe and the steep roll above the tarn.
    (77,-195,93,.83),(-5,-245,114,1.09),(14,-293,71,.94),
    (-56,-282,83,1.15),(-99,-235,136,.86),(-177,-274,135,.81),
    (49,108,58,.65),(89,92,64,.41),(135,75,47,.57),(130,38,53,.41),
    (174,-59,37,.58),(119,-72,54,.43),(122,-91,49,.52),
    (247,-111,85,.76),(301,-140,57,.7),(369,-145,76,.91),
    (322,-180,79,.78),(374,-66,65,.63),(409,-127,62,.72),
    (-122,155,82,.84),(-175,183,63,.54),(-55,185,69,.81))
PROFILE={
    # horizontal radius, second axis, vertical relief and fraction below bed
    "HugeNordicCoastalCliff_01": (6.9,4.4,8.8,.34),
    "HugeNordicCoastalCliff_02": (6.1,3.1,7.,.28),
    "MassiveNordicCoastalCliff_01": (10.5,7.6,14.3,.40),
    "MassiveTundraRockFormation_02": (14.8,10.5,6.7,.32),
    "TundraMossyBoulder_01": (3.8,2.3,1.7,.29),
    "NordicBoulder_01": (3.4,4.5,4.1,.42),
    "NordicBoulder_02": (3.4,4.1,4.,.53),
    "MossyRockFace_01": (1.9,.7,1.88,.37),
    "ForestRockFormation_05": (2.83,2.1,.61,.26),
    "ForestRockFormation_06": (3.04,2.29,.66,.28),
}
MEGA="/Game/Megascans/3D_Assets/"
FINISH="/Game/Vale/Materials/Stone/"
SIGN="Vale.Rock."
CLIFF=tuple(PROFILE)[:4]
TOE=tuple(PROFILE)[4:8]


def package(key):
    return MEGA+key.rsplit("_",1)[0]+"/SM_"+key


def validate_scans():
    record=json.loads((OUT/"Strata.json").read_text())["meshes"]
    for key,(a,b,c,_) in PROFILE.items():
        data=record["SM_"+key]
        assert data["path"]==package(key)
        for i,v in enumerate((a,b,c)):
            values=[abs(data[k][i]) for k in ("low","high")]
            assert max(values)<v+.06 and max(values)>.8*v,(key,values,v)


def bearings(t,x,y,width=5.):
    # A finite baseline ignores the smaller wind-cut gullies. Local X runs
    # along the contour. Local +Y points up the measured slope.
    q=t.ground
    gx=q(x+width,y)-q(x-width,y)
    gy=q(x,y+width)-q(x,y-width)
    return atan2(-gx,gy),hypot(gx,gy)/(width*2.)


def fault(t,spec,*,split_faces=True):
    rows=seam(t,spec)
    if split_faces:
        from scarps import split
        yield from split(t,rows)
    else:
        yield from rows


def seam(t,spec):
    cx,cy,length,scale=spec
    axis,slope=bearings(t,cx,cy,14.)
    rng=Random(t.seed+11939*int(cx)+int(cy))
    along=-length*.5
    while along<length*.5:
        wave=3.1*sin(along*.11)+2.4*sin(along*.254+.5)
        offset=rng.uniform(-1.1,1.1)+wave
        x=cx+cos(axis)*along-sin(axis)*offset
        y=cy+sin(axis)*along+cos(axis)*offset
        angle,incline=bearings(t,x,y)
        yaw=degrees(angle)+rng.uniform(-20.,20.)
        key=rng.choices(CLIFF,(.31,.32,.18,.19))[0]
        a,b,h,d=PROFILE[key]
        s=scale*rng.uniform(.85,1.48)
        width=a*s
        along+=max(4.,width*rng.uniform(1.05,1.87))
        if max(abs(x),abs(y))+width>t.half or incline<.21:
            continue
        if t.space(x,y)<min(28.,hypot(a,b)*s+1.9) or t.water(x,y)[0]<width+5.:
            continue
        # The toe is inset into bedrock. A small roll avoids rows of
        # unnaturally horizontal flat tops, even at grazing angles.
        k=s*rng.uniform(.77,1.39)
        z=t.ground(x,y)-h*k*d
        yield key,(x,y,z),yaw,rng.uniform(-12.,10.),rng.uniform(-7.,9.),(s,s,k)
        for _ in range(rng.randint(2,6)):
            key=rng.choice(TOE)
            c,e,h,d=PROFILE[key]
            p,q=rng.uniform(-1.26,1.24)*width,rng.uniform(.47,1.52)*s*b
            u,v=x+cos(angle)*p-sin(angle)*q,y+sin(angle)*p+cos(angle)*q
            m=s*rng.uniform(.55,1.51)
            gap=hypot(c,e)*m+1.8
            if (max(abs(u),abs(v))+gap>t.half or t.space(u,v)<gap or t.water(u,v)[0]<gap):
                continue
            yield key,(u,v,t.ground(u,v)-h*d*m),yaw+rng.uniform(-48.,48.),rng.uniform(-12.,12.),rng.uniform(-12.,10.),(m,m,m)


def lake_talus(t, lake="Lake_Glass_Tarn", limit=1.):
    """Erosion cones lead to the water's edge beneath the steep backwall.

    Follow the live clockwise or anticlockwise contour. Reject slopes that
    drain away from the pool and mouths where the two water surfaces meet.
    Keep the shallow, level foreground relatively open.
    """
    level,ring=t.water.stations["lakes"][lake]
    sign=1. if sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(ring,[*ring[1:],ring[0]]))>0. else -1.
    jump=0
    for i,(x,y) in enumerate(ring):
        if i<jump:
            continue
        rng=Random(t.seed+25189+163*i)
        a,b=ring[i-4],ring[(i+4)%len(ring)]
        axis=atan2(b[1]-a[1],b[0]-a[0])
        c,s=cos(axis),sin(axis)
        def along(u,v):
            return x+u*c+v*sign*s,y+u*s-v*sign*c
        rise=max((t.ground(*along(0.,v))-level)/v for v in (6.,12.,16.))
        if rise<.26 or rng.random()>.43:
            continue
        radius=rng.uniform(3.2,5.1)+rise*1.86
        reach=min(2.,.18+rise*1.16)*limit
        jump=i+round(1.63*radius)
        # Interleaved teeth on the high side of the bench. Orient the
        # longest approximately along strike with one cross joint.
        for j in range(3):
            u,v=(rng.uniform(-1.7,1.7)*j,(4.1,10.4,16.)[j]*rng.uniform(.84,1.28))
            px,py=along(u,v)
            h=t.ground(px,py)
            if h<=level+.86 or t.water(px,py)[0]<1.4:
                continue
            key=rng.choices(CLIFF,(.36,.19,.38,.07))[0] if j else rng.choice(TOE[:3])
            a,b,z,d=PROFILE[key]
            f=reach*rng.uniform(.73,1.26)
            lip=f*rng.uniform(.84,1.18)
            if t.space(px,py)<min(28.,hypot(a,b)*f+1.6):
                continue
            dip=rng.uniform(-14.,3.)*sign
            base=h-.53*z*lip
            yield key,(px,py,base),degrees(axis)+rng.uniform(-33.,18.),rng.uniform(-12.,13.),dip,(f,f*.91,lip)
        # Broken scree tapers with distance out over the shelf. Keep the
        # underside of each stone below the ground and the waterside toes
        # clearly above the seasonal low-water line.
        for j in range(32):
            u,v=rng.gauss(0.,radius*.72),rng.uniform(-2.87,8.48)
            px,py=along(u,v)
            h=t.ground(px,py)
            if h<level-1.11:
                continue
            key=rng.choice(TOE)
            a,b,z,d=PROFILE[key]
            f=min(1.,reach)*rng.uniform(.09,.63)*ramp(-6.,1.4,v)
            if f<.066 or t.space(px,py)<hypot(a,b)*f+.9:
                continue
            yield key,(px,py,h-z*f*rng.uniform(.23,.55)),degrees(axis)+rng.uniform(-61.,64.),rng.uniform(-14.,18.),rng.uniform(-8.,8.),(f,f,f)


def placements(t):
    from bedding import fitted
    from Biomes.Dreams import footings
    import scarps
    yield from footings.placements(t)
    yield from fitted(t.ground,scarps.split(t,lake_talus(t)),PROFILE)
    for line in BANDS:
        yield from fitted(t.ground,fault(t,line),PROFILE)
    yield from scarps.walls(t)
    # Solid headwall, inset beneath the narrow flagstone layers of the
    # upper shelf. Leave the entire jet and its downstream pool open.
    yield "HugeNordicCoastalCliff_02",(148.6,-10.68,16.54),84.,-2.,1.,(.584,.93,1.66)
    yield "HugeNordicCoastalCliff_01",(149.2,-12.1,21.73),101.,1.,-5.,(.357,.72,.765)
    yield "NordicBoulder_02",(147.84,-11.62,10.43),104.,-7.,2.,(.89,.81,1.97)
    yield "TundraMossyBoulder_01",(144.58,-10.67,10.83),80.,2.,3.,(.84,.72,1.14)
    yield "MossyRockFace_01",(146.34,-11.54,10.40),78.,-5.,-7.,(.92,1.01,2.23)
    # Two seams embedded in the right wall, outside the swept spillway.
    yield "MossyRockFace_01",(147.22,-13.28,14.2),81.,18.,-8.5,(1.11,.65,2.77)
    yield "MossyRockFace_01",(147.785,-13.75,18.55),78.,11.,-10.5,(1.,.72,1.76)
    yield "HugeNordicCoastalCliff_01",(151.25,-25.41,19.7),74.,1.7,-9.,(.62,1.15,1.04)
    # A concave notch under the upstream Tor was visible only on a dive.
    # Seat the scan on its own undercut gneiss rib on the left side of the
    # plunge pool. Carry the toe down the bank, out of the swim corridor.
    yield "NordicBoulder_01",(146.55,-22.06,9.12),83.,4.,-7.,(.73,.81,.95)
    yield "MossyForestBoulder_04",(146.67,-19.88,8.52),-39.,-3.,6.,(1.11,1.08,1.62)
    yield "MossyForestBoulder_04",(144.29,-21.89,9.57),141.,-9.,-21.,(1.38,1.16,1.22)
    yield "MossyRockFace_02",(145.72,-20.47,9.19),12.,-8.,3.,(.95,.88,1.53)
    yield "MossyForestBoulder_01",(143.55,-20.64,9.52),-13.,4.,5.,(1.22,1.3,1.07)
    yield "MossyForestBoulder_03",(142.39,-21.24,9.7),28.,2.,-7.,(.83,.81,.85)
    yield "MossyForestBoulder_07",(144.24,-20.19,9.38),62.,2.,-6.,(.97,1.34,.71)
    # Flat, weathered slabs emerge through the path just below the viewpoint.
    for i,(x,y,scale,yaw) in enumerate(((47.,165.,1.,-37.),(43.,163.,1.5,6.),
                                       (54.7,161.,1.32,-8.),(59.,161.2,1.7,23.),
                                       (63.7,159.1,1.3,-4.),(49.8,162.2,.82,18.))):
        key="ForestRockFormation_0"+str(5+i%2)
        # A long cross-slope slab can present its low edge above the lane.
        # Lower its shoulder into the grade. The leading lip was 46 cm on
        # the uphill sweep, above the pawn's 44 cm step.
        shoulder=max(0.,scale-1.5)*.95
        yield key,(x,y,t.ground(x,y)-.17*scale-shoulder),yaw,0.,0.,(scale,scale,scale*.86)


def groups(world,rows,*,layer="Strata",name="Rib",solid=True,visible=1240.,shadow=True,water=False):
    """Thin wrapper over the shared editor-side static instancing tool."""
    import unreal as u
    from common import load,metres
    sets=defaultdict(list)
    for key,p,yaw,pitch,roll,s in rows:
        path=key if key.startswith("/") else package(key)
        sets[path].append(u.Transform(metres(p),u.Rotator(roll,pitch,yaw),u.Vector(*s)))
    counts={}
    for path,poses in sorted(sets.items()):
        group=u.ValeEditorTasks.make_group(world,load(path),poses,int(visible*100),solid)
        assert group and group.get_instance_count()==len(poses)
        if not shadow:
            group.set_cast_shadow(False)
        a=group.get_owner()
        key=name+"_"+path.split("/")[-1].removeprefix("SM_")
        a.set_actor_label(key)
        a.set_folder_path("Vale/"+layer)
        a.set_editor_property("tags",["Vale.Generated."+layer,SIGN+key]+(["ValeWaterTerrain"] if water else []))
        counts[key]=len(poses)
    return counts


def weathering(world,refresh=False):
    """Override colour in child instances of Epic's materials, never in the sample."""
    import unreal as u
    from common import M,load,save,log,new
    cache={}
    counts=Counter()
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.Actor):
        if not any(str(n).startswith(("ValeBiome.","ValeDreams.",SIGN)) for n in a.tags):
            continue
        for group in a.get_components_by_class(u.InstancedStaticMeshComponent):
            mesh=group.static_mesh
            if not mesh or not mesh.get_path_name().startswith(MEGA):
                continue
            key=mesh.get_name()
            if "Sandstone" in key:
                tint=(.33,.435,.625)
            elif any(s in key for s in ("MossyForestBoulder","MossyForestRock","SmallStonesPack","MossyRocks","MossyRockFace")):
                tint=(.525,.628,.717)
            elif any(s in key for s in ("NordicCoastal","NordicBoulder","TundraRock","TundraMoss")):
                tint=(.52,.62,.714)
            else:
                continue
            for i,slot in enumerate(mesh.get_editor_property("static_materials")):
                parent=slot.material_interface
                if not isinstance(parent,u.MaterialInstanceConstant):
                    continue
                tag=parent.get_path_name()
                if tag not in cache:
                    label="MI_Moraine_"+parent.get_name().removeprefix("MI_")
                    path=FINISH+label
                    mi,edit=new(path,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew,refresh=refresh)
                    if edit:
                        M.set_material_instance_parent(mi,parent)
                        prev=M.get_material_instance_vector_parameter_value(parent,"Albedo Tint")
                        if prev.r+prev.g+prev.b<.01:
                            raise RuntimeError(f"Unknown albedo input on {parent.get_name()}")
                        colour=u.LinearColor(prev.r*tint[0],prev.g*tint[1],prev.b*tint[2],prev.a)
                        assert M.set_material_instance_vector_parameter_value(mi,"Albedo Tint",colour)
                        # The Electric Dreams scans also have two independent
                        # overlays. Their original oxide is a strongly lit
                        # orange, especially beside the cold valley water.
                        for label,rgb in (("Oxidation Albedo Tint",(.42,.52,.73)),
                                          ("Moss Albedo Tint",(.53,.73,.60))):
                            base=M.get_material_instance_vector_parameter_value(parent,label)
                            if base.r+base.g+base.b>.001:
                                toned=u.LinearColor(base.r*rgb[0],base.g*rgb[1],base.b*rgb[2],base.a)
                                assert M.set_material_instance_vector_parameter_value(mi,label,toned)
                        names={str(n) for n in M.get_scalar_parameter_names(parent)}
                        if "Oxidation Global Intensity" in names:
                            assert M.set_material_instance_scalar_parameter_value(mi,"Oxidation Global Intensity",.61)
                        if "LichenIntensity" in names:
                            assert M.set_material_instance_scalar_parameter_value(mi,"LichenIntensity",.14)
                        M.update_material_instance(mi)
                        save(mi)
                    assert mi.get_editor_property("parent")==parent
                    cache[tag]=mi
                if group.get_material(i)!=cache[tag]:
                    group.modify()
                    group.set_material(i,cache[tag])
                counts[key]+=group.get_instance_count()
    log(f"Stone colour on {len(counts)} meshes using {len(cache)} child materials")
    import quartz
    quartz.apply(world,refresh=refresh)
    return counts


if __name__=="__main__":
    from landform import Terrain
    from Water.field import HydroField
    validate_scans()
    terrain=Terrain(HydroField.load(OUT/"Aster.json"))
    poses=list(placements(terrain))
    assert poses==list(placements(terrain)) and len(poses)==len(set(poses))
    print("Band count",len(BANDS),"poses",len(poses),Counter(p[0] for p in poses))
