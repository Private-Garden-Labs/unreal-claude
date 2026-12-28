"""Faint cool light under deep slabs where sky samples miss the entrance.

The falloff centres follow the grade of the real Epic river survey. The
existing daylight controller drives the same fittings as the bell tower.
"""
from math import dist

TAG="Vale.SeepLight."
SKY=(.747,.884,1.)
SHALE=(.957,.924,.887)
RUNOFF=(.641,.866,.895)
# Station, offset, rise above the local water, noon cd, radius, reflector.
# These alternate high and low in the passage to keep some of the long
# cross-shadow. Only Greywash has an enclosed length of channel.
PANEL=(
    (1.42,.451,1.63,9.3,4.52,SKY),
    (4.39,-.44,2.01,12.4,4.32,SHALE),
    (7.82,.83,1.16,7.4,4.15,RUNOFF),
    (11.57,-.27,2.59,14.4,5.87,SKY),
    (16.88,.41,1.43,11.3,5.62,SHALE),
)


def plan(s,panel=PANEL):
    for i,(u,v,rise,cd,radius,colour) in enumerate(panel):
        p=s.xyz(u,v,s.level(u,v)-s.origin[2]+rise)
        yield TAG+s.name+str(i+1),p,cd,radius,colour


def install(s):
    from common import fill
    for tag,p,cd,r,colour in plan(s):
        fill(p,tag[len(TAG):]+" | Roof",tag,"Cleft",cd,r,colour,
             source=.72,soft=.85,specular=.047,distance=52.,fade=14.)


def inspect(world,s):
    import unreal as u
    sites={row[0]:row[1:] for row in plan(s)}
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.PointLight):
        tags=[str(tag) for tag in a.tags if str(tag).startswith(TAG)]
        if not tags:
            continue
        tag,=tags
        p,cd,r,_=sites.pop(tag)
        assert a.actor_has_tag("Vale.DayBounce") and a.actor_has_tag("Vale.Generated.Cleft")
        assert dist(p,(a.get_actor_location()*.01).to_tuple())<.001
        c=a.get_component_by_class(u.PointLightComponent)
        assert c.get_editor_property("intensity_units")==u.LightUnits.CANDELAS
        assert abs(c.get_editor_property("intensity")-cd)<.001
        assert abs(c.get_editor_property("attenuation_radius")-100.*r)<.01
        assert not c.get_editor_property("cast_shadows")
        assert c.get_editor_property("volumetric_scattering_intensity")==0.
        assert c.get_editor_property("indirect_lighting_intensity")==0.
    if sites:
        raise ValueError(f"Missing chamber bounces {sorted(sites)}")
    return dict(panels=len(PANEL),max_radius=max(row[4] for row in PANEL),at_noon_cd=sum(row[3] for row in PANEL))
