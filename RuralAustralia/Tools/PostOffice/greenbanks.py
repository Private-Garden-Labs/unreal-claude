"""Rebuild riparian woodland, understory and submerged plant beds on the Swimming layer."""
import sys, struct
from pathlib import Path
import unreal as u
project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(project/'Tools/PostOffice'))
from river_mesh import *
from district_plan import level, routes, sites
import foreshore
def note(*a): u.log('RA_WATER '+' '.join(str(x) for x in a))
def idx(n,e): return round(n)+510+(round(e)+510)*1021
def height(n,e):
    x,y=m.floor(n),m.floor(e)
    a=idx(x,y)
    return mix(mix(bed[a],bed[a+1],n-x),mix(bed[a+1021],bed[a+1022],n-x),e-y)*.01

def sculpt():
    layer='Riverbanks'
    land.modify()
    if any(str(l.get_layer_name())==layer for l in land.get_edit_layers()):
        sub.set_heightmap_data(land,layer,[0.]*(1021*1021))
    else:assert land.create_edit_layer(layer)
    h=sub.get_heightmap_data(land,'')
    cut=[0.]*len(h)
    # Alternate point bars and steep, root-bound shelves. Leave the bridge,
    # mountain lip, old road and all survey pins at their measured elevations.
    for e in range(-336,256):
        mid,w,stage,rise=rows[e]
        grade=rows[e-1][2]-rows[e+1][2]
        if grade>.37 or abs(e+4)<11 or -267<e<-214:continue
        for sign in (-1,1):
            t=smooth(.03,.81,sign*sin(.104*e+.44*sin(e*.25)))
            # The outside bend just upstream from the bridge has a broad ledge.
            preferred=sign>0 and -25<=e<=-15
            if preferred:t=smooth(-25,-22,e)*smooth(-15,-18,e)
            if t==0:continue
            bank=round(mid+w*sign)
            for k in range(-2,6):
                n=bank+k*sign
                if any(hypot(n-x,e-y)<5 for x,y,*_ in stops.values()):continue
                i=idx(n,e)
                z=h[i]*.01
                lip=.54+.12*sin(.33*e)+.08*cos(e*.61)
                if k>=0:target=stage+lip+.105*k+.03*sin(n+e)
                else:target=min(z,stage-1.74+.36*(k+1))
                cut[i]=100*(target-z)*t*smooth(5,1,k)
    sub.set_heightmap_data(land,layer,cut)
    return list(sub.get_heightmap_data(land,''))

def near_path(n,e,margin):
    if any(abs(n-x)<26+margin and abs(e-y)<37+margin for x,y,_ in sites.values()):return True
    if abs(n+304)<34+margin and abs(e+4)<6+margin:return True
    if any(hypot(n-x,e-y)<3.1+margin for x,y,*_ in stops.values()):return True
    if -84<n<109 and -165<e<177:
        for route in routes:
            for (x,y,_),(a,b,_) in zip(route,route[1:]):
                t=clamp(((n-x)*(a-x)+(e-y)*(b-y))/((a-x)**2+(b-y)**2))
                if hypot(n-mix(x,a,t),e-mix(y,b,t))<3.4+margin:return True
    return False

def humidity(n,e,z):
    mid,w,stage,_=rows[round(e)]
    r=abs(n-mid)-w
    floodplain=smooth(-356,-336,e)*smooth(320,270,e)*smooth(51,1,r)
    strand=smooth(58,14,shore(n)-e)*smooth(-3,19,shore(n)-e)
    isle=smooth(354,371,e)*smooth(-1,.8,z)
    return max(floodplain,.73*strand,isle)

def bake_moisture():
    # The colour map is sampled in world space so the grass roots and ground
    # retain matching colour through every landscape LOD.
    out=bytearray(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,1024,1024,24,32))
    for e in range(-512,512):
        for n in range(-512,512):
            if max(abs(n),abs(e))>509:
                out.extend((0,0,0))
                continue
            z=bed[idx(n,e)]*.01
            river=humidity(n,e,z)
            patch=.59+.22*sin(n*.068+cos(.16*e))+.12*cos(.076*e-.2*n)+.09*sin(.51*e+.34*n)
            stage=rows[e][2] if river>.03 or e>=285 else -45
            green=(.29*patch+river*(.41+.6*patch))*smooth(-.06,.91,z-stage)*(1.-road[idx(n,e)]/255.)
            if n>-125 and n<122 and -183<e<181:green*=.5
            mid,w,level_z,_=rows[e]
            margin=smooth(6.,1.5,abs(n-mid)-w)*smooth(-350,-347,e)
            margin=max(margin,smooth(281,286,e))
            out.extend((round(255*margin),round(255*clamp(.5+(z-level_z)*.25)),round(255*clamp(green))))
    path=project/'Saved/PostOffice/T_WattleSoil.tga'
    path.write_bytes(out)
    task=u.AssetImportTask()
    task.filename=str(path)
    task.destination_path='/Game/PostOffice'
    task.automated=True
    task.replace_existing=True
    task.save=True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex=u.load_asset('/Game/PostOffice/T_WattleSoil')
    tex.modify()
    tex.set_editor_property('srgb',False)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
    assert lib.save_loaded_asset(tex,False)

def tuft():
    verts=[];normals=[];cols=[];tri=[];uv=[]
    for j in range(58):
        yaw=rand(0,6.28)
        a,b=cos(yaw),sin(yaw)
        h=rand(15,54)
        w=rand(.55,1.63)
        radius=rand(0,41)
        n,e=a*radius,b*radius
        c=rand(.51,1.22)
        gold=rand(0,.14) if j%9==0 else 0
        for k in range(4):
            t=k/3
            size=w*(1-.955*t*t)
            for s in (-1,1):
                reach=(t*.11+t*t*.63)*h
                verts.append(V(n+reach*a+b*size*s,e+reach*b-a*size*s,h*(t-.28*t*t*t)-6))
                normals.append(V(*unit((a*.31+s*b*.32,b*.31-s*a*.32,1))))
                cols.append(u.LinearColor(c*(.025+(.136+gold)*t*t),c*(.05+.236*t),c*(.012+.033*t),1))
                uv.append(u.Vector2D(t,s))
            if k:
                i=len(verts)-4
                tri.extend([u.IntVector(i,i+2,i+1),u.IntVector(i+1,i+2,i+3)])
    return surface('SM_WattleGrass','M_SaltGrass',verts,normals,tri,uv,cols)

def plant():
    groups=defaultdict(list)
    def place(key,n,e,z,s,slender=1.,lean=0.):
        groups[key].append(u.Transform(V(100*n,100*e,100*z),u.Rotator(0,lean,rand(-180,180)),V(s,s,s*slender)))
    # Maintain a gap around established trees, including hand-placed landmarks.
    dots=defaultdict(list)
    def reserve(n,e):
        dots[round(n/10),round(e/10)].append((n,e))
    def near(n,e,spacing):
        x,y=round(n/10),round(e/10)
        return any(hypot(n-a,e-b)<spacing for i in range(x-1,x+2) for j in range(y-1,y+2) for a,b in dots.get((i,j),[]))
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
        if a.static_mesh_component.static_mesh and a.static_mesh_component.static_mesh.get_name().startswith('SM_Tree'):
            p=a.get_actor_location()
            reserve(p.x*.01,p.y*.01)
    for f in u.GameplayStatics.get_all_actors_of_class(world,u.InstancedFoliageActor):
        for c in f.get_components_by_class(u.InstancedStaticMeshComponent):
            if c.static_mesh and c.static_mesh.get_name().startswith('SM_Tree'):
                for j in range(c.get_instance_count()):
                    p=c.get_instance_transform(j,True).translation
                    reserve(p.x*.01,p.y*.01)
    # Seed clustered woodland with open glades on dry ground, denser at bends.
    for i in range(3600):
        if i<2030:
            e=rand(-344,290)
            mid,w,stage,_=station(e)
            n=mid+pick([-1,1])*(w+rand(1.7,37))
        else:
            n,e=rand(-420,420),rand(-421,344)
        z=height(n,e)
        if z<rows[round(e)][2]+.16 and (e>285 or abs(n-rows[round(e)][0])<rows[round(e)][1]+6):continue
        if e>shore(n)-12 or near_path(n,e,2.1) or road[idx(n,e)]>14:continue
        wet=humidity(n,e,z)
        if rand(0,1)>.24+.69*wet+.16*cos(.124*n+.087*e) or near(n,e,8.7-wet*3.85):continue
        slope=hypot(height(n+.5,e)-height(n-.5,e),height(n,e+.5)-height(n,e-.5))
        if slope>.94 or z>96:continue
        reserve(n,e)
        s=rand(.49,.98)
        place(pick(['Tree_M_01','Tree_M_02','Tree_S_01','Tree_M_03','Tree_M_04','Tree_L_01']),n,e,z-.31,s,rand(.89,1.15),rand(-4,4))
    # Coarse woody debris, grassy clearings, low canopy and narrow reed beds.
    for i in range(6580):
        if i<3070:
            e=rand(-344,296)
            mid,w,stage,_=station(e)
            n=mid+pick([-1,1])*(w+rand(-.67,16))
        elif i<4160:
            n=rand(-403,403)
            e=shore(n)-rand(12,46)
        else:n,e=rand(-444,444),rand(-435,278)
        if near_path(n,e,.1) or road[idx(n,e)]>76:continue
        z=height(n,e)
        wet=humidity(n,e,z)
        if e>shore(n)-9 or z>92:continue
        stage=rows[round(e)][2] if wet>.29 and n<-139 else -30
        if z<stage-.22:continue
        if z>stage+.65 and i%8==0:place(pick(['GrassTree_01','GrassTree_02','GrassTree_03']),n,e,z-.14,rand(.33,.86))
        if i%85==1 and z>stage and abs(height(n+1,e)-z)<.32:
            place('Log_S_01',n,e,z-.18,rand(.52,1.08))
        for j in range(14 if wet>.32 else 6):
            x,y=n+rand(-1.75,1.75),e+rand(-1.75,1.75)
            g=height(x,y)
            if abs(g-z)>.86 or g<stage-.21 or road[idx(x,y)]>88:continue
            if g-stage<.57:plant='Sedge'
            elif j%5==1:plant='Scatter_01_'+pick('ABDGHJ')
            else:plant='Blade'
            scale=rand(.5,1.35)*(.85+.26*wet)
            place(plant,x,y,g-.045,scale,rand(.74,1.34),rand(-11,11))
    # Dense runs of ribbon weed near submerged shelves, with gaps of open sand.
    for i in range(1500):
        if i<850:
            e=rand(-338,290)
            mid,w,stage,_=station(e)
            n=mid+pick([-1,1])*w*rand(.28,.99)
        else:
            n=rand(-306,286)
            e=shore(n)+rand(5,69)
        for j in range(8):
            x,y=n+rand(-1.6,1.6),e+rand(-1.8,1.8)
            z=height(x,y)
            d=rows[round(y)][2]-z
            if d<.65 or d>8.5 or abs(z-height(x+.4,y))>.9:continue
            place(pick(['Blade','Sedge','Sedge']),x,y,z-.11,rand(.55,1.42),min(d*.84,rand(1.4,2.95)),rand(-18,18))
    for name,group in sorted(groups.items()):
        ft=types[name]
        u.InstancedFoliageActor.add_instances_and_wait(world,ft,group)
        note('Planted',name,len(group))

def lighting():
    light,=u.GameplayStatics.get_all_actors_of_class(world,u.DirectionalLight)
    c=light.light_component
    light.modify()
    c.modify()
    for k,v in dict(dynamic_shadow_cascades=4,dynamic_shadow_distance_movable_light=8500.,
        cascade_distribution_exponent=2.45,cascade_transition_fraction=.19,shadow_resolution_scale=2.,
        light_source_angle=1.05,light_color=u.Color(255,244,228,255)).items():c.set_editor_property(k,v)
    sky,=u.GameplayStatics.get_all_actors_of_class(world,u.SkyLight)
    s=sky.light_component
    sky.modify()
    s.modify()
    s.set_editor_property('intensity',1.22)
    s.set_editor_property('occlusion_max_distance',940.)
    fog,=u.GameplayStatics.get_all_actors_of_class(world,u.ExponentialHeightFog)
    f=fog.get_component_by_class(u.ExponentialHeightFogComponent)
    fog.modify()
    f.modify()
    f.set_editor_property('fog_density',.0114)
    f.set_editor_property('fog_height_falloff',.27)
    f.set_volumetric_fog(True)
    f.set_editor_property('volumetric_fog_distance',9400.)
    f.set_editor_property('volumetric_fog_scattering_distribution',.54)
    note('Lighting',c.get_editor_property('dynamic_shadow_cascades'))

world=maps.load_map(level)
land,=u.GameplayStatics.get_all_actors_of_class(world,u.Landscape)
sub=u.get_editor_subsystem(u.LandscapeEditorSubsystem)
road=(project/'Saved/PostOffice/Atlas0Roadside.r8').read_bytes() if (project/'Saved/PostOffice/Atlas0Roadside.r8').exists() else bytes(1021*1021)
rng.seed(7141)
rand,pick=rng.uniform,rng.choice
lighting()
bed=sculpt()
bake_moisture()
foreshore.apply(land)
blades=tuft()
names=['Tree_S_01','Tree_M_01','Tree_M_02','Tree_M_03','Tree_M_04','Tree_L_01','GrassTree_01','GrassTree_02','GrassTree_03','Log_S_01','Blade','Sedge']
names+=['Scatter_01_'+i for i in 'ABDGHJ']
refs={s.split('.')[-1][3:]:s for s in lib.list_assets('/Game/RuralAustralia',True) if '/FT_' in s}
types={}
for name in names:
    dest=root+'FT_Wattle_'+name
    asset=lib.load_asset(dest) if lib.does_asset_exist(dest) else lib.duplicate_asset(refs['Scatter_01_A' if name in ('Blade','Sedge') else name],dest)
    assert asset
    if name in ('Blade','Sedge'):
        asset.modify()
        asset.set_editor_property('mesh',blades if name=='Blade' else lib.load_asset(root+'SM_SaltGrass'))
        asset.set_editor_property('cull_distance',u.Int32Interval(min=3400,max=5400))
    assert lib.save_loaded_asset(asset,False)
    u.InstancedFoliageActor.remove_all_instances(world,asset)
    types[name]=asset
plant()
assert maps.save_packages([world.get_outer()],False)
note('Saved vegetation')
