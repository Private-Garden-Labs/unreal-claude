"""Plant palette, bank-following outcrops and art-directed ridges for Aster Vale.

Locations are metres in the basin survey. Terrain and river references are resolved
before the cooked instances are stamped by Epic's PCG components.
"""
from math import atan2,degrees,hypot
import basin
from Biomes.Botany import plants
from Biomes.Dreams import palette as ed

MEGASCANS="/Game/Megascans/"
HORNBEAM=MEGASCANS+"3D_Plants/EuropeanHornbeam/Geometry/SimpleWind/SM_EuropeanHornbeam_"
SPRUCE="/Game/Vale/Uplands/SM_FellSpruce"


def ecosystem():
    def variations(family, numbers, scale=1., *, plant=False, **common):
        category="3D_Plants/" if plant else "3D_Assets/"
        stem=MEGASCANS+category+family+"/SM_"+family+"_"
        return [dict(mesh=f"{stem}{index:02}",scale=scale,**common) for index in numbers]

    trees=[dict(mesh=HORNBEAM+"Forest_"+n,weight=w) for n,w in
           (("01",.5),("04",1.),("07",1.3),("08",.9),("09",.46),("10",.35))]
    young=[dict(mesh=HORNBEAM+"Sapling_"+n) for n in ("01","03","06")]
    kit=plants.palette()
    kit.update(canopy=trees,conifer=[dict(mesh=SPRUCE,scale=1.)],sapling=young,
        shrub=variations("Elderberry",(1,3,5,12),plant=True),
        fern=(variations("BeechFern",(1,2,8,11,13),plant=True)
              +variations("YellowArchangel",(3,9),plant=True,weight=.67)
              +variations("WhiteWindflower",(3,),plant=True,weight=.32)),
        fallen=variations("OldTreeBranch",(2,4,6),.84)+variations("OldFallenTree",(1,),.76,weight=.51),
        rock=variations("MossyForestBoulder",(2,3,7),.67)+variations("MossyForestRock",(2,),1.1),
        scree=variations("SmallStonesPack",(9,11,13),.79,sink=.012),
        crop=plants.crops())
    return ed.blend(kit)


# +1 east / -1 west when a river heads south. The key is a stable survey
# station in X, so sliding a bend also relocates its banks, toes and gravel.
BANKS=[
    ("Aster",134,-1,"IvyBank",.84),
    ("Aster",117,-1,"RootBank",.67),
    ("Aster",104,1,"RootBank",.51),
    ("Aster",85,-1,"IvyBank",.81),
    ("Aster",73,1,"RootBank",.45),
    ("Aster",52,-1,"RootBank",.56),
    ("Aster",22,-1,"IvyBank",.48),
    ("Aster",6,-1,"RootBank",.42),
    ("Aster",-46,1,"RootBank",.43),
    ("Aster",-63,-1,"IvyBank",.79),
    ("Aster",-102,-1,"RootBank",.78),
    # Leave the unpaved right-bank shelf continuous. Seat the ivy on
    # the far wall, keeping its downstream toe inside the creek.
    ("Greywash",69,1,"IvyBank",.43),
    ("Greywash",26,1,"RootBank",.52),
    ("Greywash",-18,-1,"RootBank",.57),
    ("Greywash",-94,1,"IvyBank",.68),
    ("Fell_Beck",179,1,"RootBank",.6),
    ("Fell_Beck",221,-1,"IvyBank",.47),
    ("Low_Water",-311,1,"IvyBank",1.06),
    ("Low_Water",-351,-1,"RootBank",.92)]
RIFFLES=[
    ("Aster",111,.48,.58),("Aster",102,-.67,.66),("Aster",91,.64,.43),
    ("Aster",48,-.77,.41),("Aster",15,-.72,.47),("Aster",-52,-.72,.62),
    ("Aster",-84,-.61,.66),("Greywash",54,.16,.53),("Greywash",-61,.07,.61),
    ("Fell_Beck",237,.17,.69),("Fell_Beck",195,-.32,.56),("Fell_Beck",161,.56,.42)]

# Beside the cataract, local +Y faces down valley. Drop the back of the rock
# into the ledge. Avoid a row of replicas by stepping the foot and the crown.
FACE=[
    ("LongDrop","Escarpment",150.,-31.1,10.5,73.,.79),
    ("GreenWall","Escarpment",149.3,-4.9,10.1,106.,.74),
    ("Ledge","Tor",146.3,-27.,10.7,69.,.89),
    ("Lip","Tor",146.15,-7.5,11.3,108.,.91),
    ("Spout","Tor",150.9,-25.9,20.7,76.,.75),
    ("EastRim","Tor",151.2,-1.7,20.8,124.,1.02),
    ("CascadeToe","Boulder",141.9,-27.,10.4,25.,.91),
    ("Sunken","Boulder",142.1,-10.9,10.1,114.,.8),
    ("Weep","Boulder",143.8,-9.2,11.82,99.,1.03),
    ("Cleft","Boulder",133.65,-7.2,10.1,134.,.61),
    ("Bracken","Tor",147.4,-37.4,13.7,39.,1.2),
    ("Rift","Tor",155.6,-40.3,24.45,47.,.95),
    ("Spring","Tor",157.,-32.2,25.9,52.,.8)]
# Other rock masses key off the actual local elevation. Negative Z offsets
# soak up height variation behind the front of a rock.
SLOPES=[
    ("OldYew","Boulder",72.,-21.,-1.,-5.,1.1),
    ("Salt","Boulder",59.,-12.5,-.4,13.,.84),
    ("Grange","Boulder",46.,-40.,-.46,50.,.78),
    ("SplitRock","Boulder",25.,-132.,-.89,-165.,1.02),
    ("MossGarden","Tor",34.,-142.,-1.6,27.,.95),
    ("GreenGate","Escarpment",17.,-157.,-5.2,75.,.86),
    ("Hornbeam","Boulder",-13.,-126.,-.68,-76.,.75),
    ("Shoulder","Tor",96.,-81.,-1.5,31.,1.24),
    ("ReedKnoll","Boulder",-103.,53.,-.76,-148.,1.26),
    ("Isle","Boulder",-213.,24.,-.97,46.,1.04),
    ("Shore","IvyBank",-217.,-59.,-.92,12.,1.14),
    ("Gap","Escarpment",-236.,-105.,-3.1,-12.,1.2),
    ("Shepherd","Tor",299.,-130.,-1.7,-5.,1.07),
    ("Stack","Escarpment",353.1,-50.2,-5.2,137.,1.09),
    ("Thunder","Escarpment",358.,-49.,-7.5,158.,1.31),
    ("Horn","Tor",347.,-39.,-3.3,122.,1.86),
    ("Fold","Tor",356.,-62.,-2.7,78.,1.41),
    ("SnowTongue","Escarpment",398.,-154.,-7.1,39.,1.12),
    ("Tooth","Escarpment",402.,-165.,-6.9,11.,1.52),
    ("Col","Tor",395.,-173.,-2.9,51.,2.15),
    ("Sentry","Escarpment",162.,63.,-4.6,-168.,1.31),
    ("Belfry","Escarpment",31.,180.,-6.,176.,1.04),
    ("SnowBell","Tor",64.,176.,-2.4,-156.,.94)]


def patch(name,kind,x,y,z,yaw,scale):
    return dict(name=name,kind=kind,x=x,y=y,z=z,yaw=yaw,scale=scale)


def attach(t,river,station,side,kind,scale):
    line=t.water.stations["rivers"]["River_"+river]
    k=min(range(len(line)),key=lambda i:abs(line[i][0]-station))
    x,y,z,r,flow,depth=line[k]
    lo,hi=line[max(0,k-4)],line[min(len(line)-1,k+4)]
    dx,dy=hi[0]-lo[0],hi[1]-lo[1]
    d=hypot(dx,dy)
    assert d>.1 and abs(x-station)<1.5
    yaw=degrees(atan2(dy,dx))
    key=river+("_South" if station<0 else "_North")+str(abs(station))
    # Rotate the reference frame's +Y into the current or into the bank normal.
    if kind=="Rapids":
        amount=side*r
        yaw-=90.
        z-=scale*.36
    else:
        amount=side*(r+(.63 if river=="Fell_Beck" and station==221 else .05))
        if side==-1:
            yaw+=180.
        z-=scale*.23
    return patch(key,kind,x+dy*amount/d,y-dx*amount/d,z,yaw,scale)


def compositions(t):
    walls=[patch(*spec) for spec in FACE]
    walls.extend(patch(name,kind,x,y,t.ground(x,y)+dz,yaw,size)
                 for name,kind,x,y,dz,yaw,size in SLOPES)
    banks=[attach(t,*spec) for spec in BANKS]
    banks.extend(attach(t,r,x,side,"Rapids",s) for r,x,side,s in RIFFLES)
    return walls,banks


def compose(world,t,channel_only=False,*,change=None):
    from common import log
    walls,banks=compositions(t)
    placements=change.impacted(banks) if change else banks if channel_only else walls+banks
    metrics=(ed.place(world,placements,region=basin.REGION,replace_all=not (change or channel_only),trim_ivy=True)
             if placements else ed.inspect(world,region=basin.REGION))
    assert all(p["name"] in metrics for p in placements)
    log(f"Stamped {len(placements)} compositions, {len(placements) if change else len(banks)} oriented by the water survey")
    return metrics


def standards(t):
    """Keep broad, light-grown crowns on the farm edges and old trees on the island."""
    from common import static_mesh,log
    for key,x,y,shape,scale,yaw in basin.STANDARDS:
        z=t.ground(x,y)
        if z<t.water(x,y)[1]+.28:
            log(f"Skipping flooded specimen {key}")
            continue
        tree=static_mesh(HORNBEAM+shape,(x,y,z-.18*scale),"Standard "+key,
                         yaw=yaw,folder="Standards",tags=["Vale.Standard."+key],
                         scale=scale,visible=570.)
        tree.static_mesh_component.set_editor_property("world_position_offset_disable_distance",8500)
    log("Placed established trees at the field boundaries")
