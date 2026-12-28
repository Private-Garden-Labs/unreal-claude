"""Lash split planks over the old nurse log, retaining its bark attachments."""
from math import cos,sin,pi,degrees,dist
from Hamlet.joinery import Design,colour,rotate,add,tint,ASH,IRON,OAK,OILED,DRIFT
from .pilgrim import crossing,SPAN,WIDTH
from . import cradle

KEY="KnottedPine"
OWNER="Plankway"
TAG="Vale.Board."
# An old snag remains on the downstream end. Bark frames are relative
# to the original spruce origin, so the fungi survive the new placement.
PIVOT=(-.065,4.59,-.727)
TRUNK=(1.505,1.14,.704)
HEMP=colour("9c8258")
HUE=colour("8a4023")


def knot(mesh,x,y,z,radius,colour_):
    """Three turns of hemp, with the loose bight tucked back inside."""
    last=None
    for i in range(37):
        a=i*pi/6.
        pt=x+radius*cos(a),y+radius*sin(a),z+i*.00124
        if last:
            mesh.rod(last,pt,.0087,colour_,"wood",6)
        last=pt
    mesh.rod((x+radius,y,z+.03),(x+.65*radius,y-.043,z-.07),.011,HEMP,"wood",6)


def rail(mesh,x):
    levels=[(-4.12,.969),(-1.85,.887),(.21,.93),(2.57,.984),(4.08,.975)]
    last=None
    for i,(y,z) in enumerate(levels):
        end=i in (0,len(levels)-1)
        radius=.075 if end else .048
        mesh.rod((x,y,-1.13 if end else -.42),(x,y,z+.09),radius,mesh.varied(DRIFT),"wood",10,radius*.92)
        mesh.rod((x,y,z+.08),(x,y,z+.096),radius*.93,OILED,"wood",10)
        mesh.beam((x,y,-.378),(.223,y,-.116),.081,.065,mesh.varied(OAK),"wood",.006)
        knot(mesh,x,y,z-.013,radius+.003,HEMP)
        knot(mesh,x,y,-.225,radius+.005,HUE if end else OILED)
        if end:
            # One quiet red mark on the two ends of the drovers' crossing.
            mesh.rod((x,y,z-.142),(x,y,z-.084),radius*.96,HUE,"wood",10)
        if i:
            a,b=levels[i-1]
            for j in range(1,21):
                f=j/20.
                q=(x+.017*sin(2.*pi*f),a+(y-a)*f,b+(z-b)*f-(.37+.023*i)*f*(1.-f))
                mesh.rod(last,q,.023,tint(HEMP,.93+.11*sin(j*2.9)),"wood",8,smooth=True)
                last=q
        last=(x,y,z)


def boarding(profiles):
    kit=Design("Crossings",1433)
    m=kit.mesh(KEY)
    rand=m.rng.uniform
    n=42
    step=SPAN/n
    # Hewn bearers straddle the bark. The repair at station 25 uses the
    # lighter heartwood of two narrow replacements after a winter flood.
    for sign in (-1,1):
        m.box("wood",.211*sign,0.,-.19,.205,SPAN+.09,.213,OILED,.014)
        m.box("wood",.21*sign,0.,-.088,.19,SPAN,.042,DRIFT)
    # A third narrow batten bridges the open board joints down the middle.
    # Without it a ground ray through the centre joint can reach the stream.
    m.box("wood",0.,0.,-.146,.13,SPAN,.108,OILED,.006)
    for i in range(n):
        y=step*(i+.5)-SPAN*.5
        fresh=i in (24,25)
        board=OAK if fresh else m.varied(DRIFT,.22)
        reach=WIDTH+rand(-.059,.071)
        x=rand(-.023,.014)
        # Keep the boot surface planar, with narrow open joints. Old
        # planks have been trimmed unevenly and patched in several places.
        m.box("boards",x,y,-.046,reach,step-(.005 if fresh else rand(.006,.014)),.092,board)
        for side in (-1,1):
            m.rod((side*.215,y-.018,-.012),(side*.215,y-.018,.002),
                  .012,IRON,"metal",7)
            if not fresh and m.rng.random()<.66:
                end=x+side*reach*.5
                q=y+rand(-.068,.068)
                m.rod((end,q,-.017),(end-side*rand(.046,.27),q+rand(-.009,.009),-.017),
                      .0177,OILED,"wood",7,.015)
    for i in cradle.STATIONS:
        y=step*(i+.5)-SPAN*.5
        m.box("wood",0.,y,-.18,WIDTH+.046,.117,.148,m.varied(OAK),.011)
        cradle.iron(m,profiles[i],y,IRON)
    rail(m,WIDTH*.5-.034)
    return kit


def plan(t):
    from Biomes.Dreams import palette
    _,anchor,turn=crossing(t)
    yaw=degrees(turn)
    return ((KEY,anchor,yaw,(1.,1.,1.)),
            (palette.windthrow()["mesh"],add(anchor,rotate(PIVOT,yaw)),yaw+90.,TRUNK))


def bracket_frames(tf):
    import unreal as u
    from Biomes.Dreams import decay
    for path,bark in decay._bark_frames():
        # Use the source PCG point datum and its parent, including the
        # hand picked offsets on sound bark used by the windthrow rule.
        yield path.partition(".")[0],u.MathLibrary.compose_transforms(bark,tf)


def bake(refresh=False):
    from common import LIB,load,log
    from Biomes.Dreams import palette
    from Hamlet import workshop
    from json import dumps
    tree=load(palette.windthrow()["mesh"])
    profiles=cradle.survey(tree,PIVOT,TRUNK,SPAN)
    test=cradle.evidence(profiles)
    class Writer(workshop.Writer):
        def save_mesh(self,asset):
            LIB.set_metadata_tag(asset,cradle.KEY,dumps(test,sort_keys=True))
            super().save_mesh(asset)
    writer=Writer()
    existing=workshop.mesh_path(KEY)
    writer.refresh=bool(refresh or (LIB.does_asset_exist(existing) and
        str(LIB.get_metadata_tag(load(existing),cradle.KEY))!=dumps(test,sort_keys=True)))
    writer.bake_all(boarding(profiles))
    log(f"Measured {test['bindings']} cross sections of fallen spruce. Drop {test['min_drop']}–{test['max_drop']} m")
    return writer.assets[KEY]


def install(world,t,refresh=False):
    from common import static_mesh,log,load
    span=bake(refresh)
    deck,spruce=plan(t)
    static_mesh(span,deck[1],"Greywash lacing",yaw=deck[2],visible=430.,
                folder=OWNER,tags=[TAG+"Span"])
    tree=static_mesh(spruce[0],spruce[1],"Old river spruce",yaw=spruce[2],scale=TRUNK,visible=430.,
                     solid=False,folder=OWNER,tags=[TAG+"Spruce"])
    bracket=list(bracket_frames(tree.get_actor_transform()))
    for i,(path,tf) in enumerate(bracket):
        p=(tf.translation*.01).to_tuple()
        obj=static_mesh(load(path),p,f"Plankway brackets {i+1}",solid=False,folder=OWNER,
                        tags=[TAG+"Bark"+str(i+1)],visible=84.)
        obj.set_actor_transform(tf,False,True)
    log(f"Nurse log under {SPAN:g} m of boards, {len(bracket)} colonies carried over")


def inspect(world,t):
    from Hamlet import workshop
    from common import LIB,V,metres,load
    from json import loads
    from itertools import product
    import unreal as u
    deck,spruce=plan(t)
    expected={}
    for tag,(key,p,yaw,scale) in (("Span",deck),("Spruce",spruce)):
        path=workshop.mesh_path(key) if key==KEY else key
        expected[tag]=(path,u.Transform(metres(p),u.Rotator(0.,0.,yaw),V(*scale)))
    fungi=list(bracket_frames(expected["Spruce"][1]))
    assert len(fungi)==4
    expected.update({"Bark"+str(i+1):item for i,item in enumerate(fungi)})
    worst=0.
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
        tags=[str(k)[len(TAG):] for k in a.tags if str(k).startswith(TAG)]
        if not tags:
            continue
        key,=tags
        path,tf=expected.pop(key)
        c=a.static_mesh_component
        assert c.static_mesh.get_path_name().partition(".")[0]==path
        assert c.is_collision_enabled()==(key=="Span")
        for pt in product((-1.,1.),repeat=3):
            loc=metres(pt)
            positions=[u.MathLibrary.transform_location(x,loc).to_tuple() for x in (a.get_actor_transform(),tf)]
            worst=max(worst,dist(*positions))
    assert not expected and worst<.05,(expected,worst)
    from .pilgrim import approaches
    banks=[round(z-t.ground(x,y),4) for x,y,z in approaches(t)[1]]
    assert max(map(abs,banks))<.12
    straps=loads(str(LIB.get_metadata_tag(load(workshop.mesh_path(KEY)),cradle.KEY)))
    assert straps==cradle.evidence(cradle.survey(load(spruce[0]),PIVOT,TRUNK,SPAN))
    return dict(banks_m=banks,length_m=SPAN,deck_m=deck[1][2],fallen=spruce[0],fungi=len(fungi),
                error_mm=round(worst*10.,3),straps=straps)
