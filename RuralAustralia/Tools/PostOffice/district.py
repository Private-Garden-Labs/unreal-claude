"""Adapt the survey and Wattle Creek assemblies to the first bushland level.
All earthworks use metres north/east from map centre. Heights are in cm.
"""
import sys
import unreal as u
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from town_mesh import *
from district_plan import *

def buildings():
    # Keep the workshop level as the source for assembly transforms and lamp settings.
    base=maps.load_map(target)
    assert base
    lights=('intensity_units','intensity','attenuation_radius','light_color','source_radius','cast_shadows')
    items=[]
    for a in u.GameplayStatics.get_all_actors_of_class(base,u.Actor):
        label=a.get_actor_label()
        if not label.startswith('WC '):continue
        name=label[3:]
        if name.startswith('Link ') or ' Gum ' in name:continue
        if name.startswith('Plant ') and int(name.split()[-1]) not in (*range(60,63),*range(170,188)):continue
        code=name[:2] if name.startswith(('EU ','US ')) else 'PO'
        src={'PO':origin,'US':V(19300,-11581,0),'EU':V(19300,2019,0)}[code]
        dest=site(code)
        p=a.get_actor_location()-src+dest
        props=None
        if isinstance(a,u.StaticMeshActor):
            c=a.static_mesh_component
            props=('mesh',c.static_mesh.get_path_name(),c.get_editor_property('cast_shadow'),c.get_collision_enabled())
        elif isinstance(a,u.PointLight):
            props=('light',{k:(a.point_light_component.get_editor_property(k).copy() if k=='light_color' else a.point_light_component.get_editor_property(k)) for k in lights})
        elif isinstance(a,u.TargetPoint):
            props=('tag',list(a.tags))
        if props:items.append((name,p,a.get_actor_rotation(),a.get_actor_scale3d(),props))
    assert len(items)>150,len(items)
    return items

def install(items):
    for name,p,r,sc,t in items:
        if t[0]=='tag':
            a=spawn(u.TargetPoint,p,name)
            a.set_editor_property('tags',t[1])
        elif t[0]=='light':
            a=spawn(u.PointLight,p,name)
            c=a.point_light_component
            c.set_mobility(u.ComponentMobility.MOVABLE)
            for k,v in t[1].items():c.set_editor_property(k,v)
        else:
            asset=u.load_asset(t[1])
            assert asset,t
            a=place(asset,p,name)
            c=a.static_mesh_component
            c.set_cast_shadow(t[2])
            c.set_collision_enabled(t[3])
        a.set_actor_rotation(r,False)
        a.set_actor_scale3d(sc)

def cut_fences(actors):
    # Shorten the dividing stock fence. Split the roadside fence, preserving the original curves either side.
    def spline(a):
        s,=a.get_components_by_class(u.SplineComponent)
        return s
    def trim(a,first,last,newpt):
        a.modify()
        s=spline(a)
        s.modify()
        for i in reversed(range(s.get_number_of_spline_points())):
            if i<first or i>last:s.remove_spline_point(i,False)
        index=0 if first else s.get_number_of_spline_points()-1
        s.set_location_at_spline_point(index,V(*newpt),u.SplineCoordinateSpace.WORLD,True)
        s.set_editor_property('spline_has_been_edited',True)
        u.RuralSite.refresh_fence(a)
        log((a.get_actor_label(),spline(a).get_number_of_spline_points()))
    road=actors['Spline_Fence2']
    log('Preparing road access')
    half=editor.spawn_actor_from_class(road.get_class(),road.get_actor_location(),road.get_actor_rotation())
    old=spline(road)
    points=[old.get_location_at_spline_point(i,u.SplineCoordinateSpace.WORLD) for i in range(old.get_number_of_spline_points())]
    spline(half).set_spline_points(points,u.SplineCoordinateSpace.WORLD,True)
    half.set_actor_label('Western roadside fence')
    s=spline(road)
    for i in range(s.get_number_of_spline_points()):
        p=s.get_location_at_spline_point(i,u.SplineCoordinateSpace.WORLD)
        if p.y<-2400:break
    trim(road,0,i-1,(8600,-1840,326))
    trim(half,i,1000,(8800,-2960,327))
    trim(actors['Spline_Fence3'],5,1000,(-4080,-190,389))

def soft(d,reach):
    v=max(0,min(1,d/reach))
    return 1-v*v*(3-2*v)

def grade(w,actors):
    # Paint into the real landscape. The profile blends back to the existing hill on both shoulders.
    l=actors['Landscape1']
    sub=u.get_editor_subsystem(u.LandscapeEditorSubsystem)
    assert sub.get_landscape_resolution(l)==u.IntPoint(1021,1021)
    layer=l.get_edit_layers()[0].get_layer_name()
    h=list(sub.get_heightmap_data(l,layer))
    mask={}
    disks=[]
    def index(x,y):return round(x)+510+(round(y)+510)*1021
    def stamp(x,y,d,z,width,blend,wobble=0):
        i=index(x,y)
        d-=width
        a=soft(d,blend)
        paint=soft(d+wobble,1.3)
        if a>0 and (i not in mask or mask[i][0]<a or (a==mask[i][0] and d<mask[i][3])):
            mask[i]=(a,z,paint,d)
    def plot(x,y,z,rx,ry):
        reach=8
        for a in range(x-rx-reach,x+rx+reach+1):
            for b in range(y-ry-reach,y+ry+reach+1):
                d=m.hypot(max(0,abs(a-x)-rx+3),max(0,abs(b-y)-ry+3))-3
                stamp(a,b,d,z,0,reach,1.5)
        for a in range(x-rx+2,x+rx,4):
            for b in range(y-ry+2,y+ry,4):disks.append(V(a*100,b*100,675))
    for k in ('EU','US'):
        x,y,z=sites[k]
        plot(x,y+3*(1 if k=='EU' else -1),z,26,32)
    plot(-22,0,400,12,12)
    plot(-2,0,400,10,9)
    for path in routes:
        for i,((x,y,z),(xx,yy,zz)) in enumerate(zip(path,path[1:])):
            dx=xx-x
            dy=yy-y
            span=m.hypot(dx,dy)
            for j in range(m.ceil(span/2)+1):
                t=j/m.ceil(span/2)
                disks.append(V((x+t*dx)*100,(y+t*dy)*100,520))
            for a in range(int(min(x,xx))-10,int(max(x,xx))+11):
                for b in range(int(min(y,yy))-10,int(max(y,yy))+11):
                    t=max(0,min(1,((a-x)*dx+(b-y)*dy)/(span*span)))
                    d=m.hypot(a-x-t*dx,b-y-t*dy)
                    if d>9:continue
                    p=z+(zz-z)*t
                    width=3.0+.19*m.sin(a*.51+b*.27)
                    stamp(a,b,d,p,width,5.5,.27*m.sin(b*1.12-a*.67))
    for i,(a,z,_,_) in mask.items():h[i]=h[i]*(1-a)+z*a
    log('Modifying landscape')
    l.modify()
    sub.set_heightmap_data(l,layer,h)
    for nm in l.get_target_layer_names():
        buf=list(sub.get_weightmap_data(l,layer,nm))
        dirty=False
        for i,(_,z,paint,d) in mask.items():
            val=1 if str(nm)=='LandscapeLayer_Dirt' else 0
            v=buf[i]*(1-paint)+val*paint
            if abs(v-buf[i])>.001:dirty=True
            buf[i]=v
        if dirty:sub.set_weightmap_data(l,layer,nm,buf)
    h=list(sub.get_heightmap_data(l,''))
    log(('Graded',len(mask),'vertices, heights',[(a,h[index(*sites[a][:2])]) for a in sites]))
    # Open the gate to the old track at its original elevation.
    cleared=u.RuralSite.clear_ground(w,disks)
    log(('Cleared',cleared,'instances'))
    assert cleared>200
    return h

def site(k):
    x,y,z=sites[k]
    return V(x*100,y*100,z)

def main():
    log('Reading structures')
    items=buildings()
    import post_office as workshop
    # Retain the complete front of the building and remove just the workshop's two crossing fences.
    faces=data[timber]
    station=bake(timber,faces[:workshop.fence_first]+faces[workshop.fence_last:],'SM_District_PO_')
    items=[(name,p,r,sc,(kind[0],station.get_path_name(),*kind[2:]) if name=='rough_wood' else kind)
           for name,p,r,sc,kind in items]
    data.clear()
    log(('Read',len(items)))
    w=maps.load_map(level)
    assert w
    actors={a.get_actor_label():a for a in u.GameplayStatics.get_all_actors_of_class(w,u.Actor)}
    if 'WC Station origin' not in actors:
        cut_fences(actors)
        h=grade(w,actors)
    else:
        for name,a in actors.items():
            if name.startswith('WC '):assert editor.destroy_actor(a)
        h=list(u.get_editor_subsystem(u.LandscapeEditorSubsystem).get_heightmap_data(actors['Landscape1'],''))
    p,=u.GameplayStatics.get_all_actors_of_class(w,u.PlayerStart)
    p.modify()
    p.set_actor_location_and_rotation(site('Gate')+V(0,0,107),u.Rotator(0,-3,180),False,True)
    install(items)
    dress(w,h)
    assert maps.save_packages([w.get_outer()],False)
    log('District saved')

def dress(w,h):
    rng.seed(1868)
    def ground(n,e):
        x=n/100+510
        y=e/100+510
        i=int(x)+1021*int(y)
        s=x-int(x)
        t=y-int(y)
        return (1-t)*(h[i]*(1-s)+h[i+1]*s)+t*(h[i+1021]*(1-s)+h[i+1022]*s)
    def pt(n,e,dz=0):return (-e,-n,ground(n,e)+dz)
    def section(tag,base=(0,0,0)):
        for k,faces in data.items():
            items=[([sub(p,base) for p in points],no,c,uv) for points,no,c,uv in faces]
            mesh=bake(k,items,'SM_District_'+tag+'_')
            a=place(mesh,point(*base),tag+' '+names[k])
            if k==lit:a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        data.clear()
    # Two-faced direction boards and a small notice hood overlooking the junction.
    x,y,z=-803,550,440
    for s in (-1,1):
        beam(x+s*202,y,z-84,z+323,15,20,walnut)
        box(flat,x+s*202,y,z+320,21,24,7,brass)
    for dz,c in ((284,rgb('832e33')),(214,rgb('1e3b61')),(144,teal)):
        box(timber,x,y,z+dz,489,32,64,walnut)
        for side in (-1,1):box(flat,x,y+18*side,z+dz,474,6,52,c)
    slope(x,y-34,z+329,y,z+344,527)
    slope(x,y,z+344,y+34,z+329,527)
    # Benches on the two sides of the forecourt.
    for s in (-1,1):
        x,y,z=s*635,1040,400
        for dx in (-86,86):
            for dy in (-20,20):beam(x+dx,y+dy,z-10,z+(95 if dy>0 else 43),9,10,walnut)
            rail(flat,(x+dx,y-25,z+40),(x+dx,y+25,z+40),7,8,teal)
        for dy in (-18,0,18):box(wood,x,y+dy,z+46,212,16,6,honey)
        for dz in (66,84):box(timber,x,y+12,z+dz,212,6,16,honey)
    # Old pillar box with a brass mail slot.
    x,y,z=455,823,400
    for dz,r,height,c in [(0,40,9,black),(9,35,16,black),(25,32,108,red),(133,37,8,rust),(141,40,7,red)]:
        pole(x,y,z+dz,height,r,c,n=32)
    pole(x,y,z+148,12,39,red,n=32,r2=19)
    pole(x,y,z+160,6,18,brass,n=24,r2=4)
    for dz,c,d in ((111,brass,13),(111,black,7),(67,trim,31)):
        box(flat,x,y-32-(c==black)*3,z+dz,34,4,d,c)
    section('Station',(0,840,400))
    def fence(points):
        prev=None
        for a,b in zip(points,points[1:]):
            count=m.ceil(m.dist(a,b)/295)
            for i in range(0 if not prev else 1,count+1):
                n,e=(a[j]+(b[j]-a[j])*i/count for j in (0,1))
                p=pt(n,e)
                beam(*p[:2],p[2]-27,p[2]+rng.uniform(117,129),15,15,walnut)
                if prev:
                    for dz in (45,94):
                        rail(timber,plus(prev,(0,0,dz)),plus(p,(0,0,dz)),10,15,honey)
                prev=p
    fence([(-3510,-1310),(-1140,-1310),(-640,-1020),(-640,-580)])
    fence([(-3510,1260),(-1560,1260),(-1040,1550),(-1030,2130)])
    fence([(625,1730),(710,790),(1180,525),(2150,421)])
    fence([(1070,-1020),(2030,-1420),(2890,-2010),(3620,-2745)])
    section('Paddocks')
    # A galvanised windpump pumps into a corrugated rainwater tank beside the post office.
    x,y,z=1570,1610,ground(-1610,-1570)
    legs=[]
    for dx,dy in ((1,1),(1,-1),(-1,-1),(-1,1)):
        def leg(t):return (x+dx*(151-113*t),y+dy*(151-113*t),z+978*t)
        rail(flat,leg(-.14),leg(1),15,15,zinc)
        legs.append([leg(j/4) for j in range(5)])
    for a,b in zip(legs,legs[1:]+legs[:1]):
        for j in range(4):
            rail(flat,a[j+1],b[j+1],8,8,shade)
            rod(flat,a[j],b[j+1],2.7,zinc,6)
            rod(flat,b[j],a[j+1],2.7,zinc,6)
    top=z+1132
    pole(x,y,z+953,187,13,shade)
    rod(flat,(x,y-107,top),(x,y+151,top),12,zinc)
    def wheel(r,t,d=0):return (x+r*m.cos(t),y-92+d,top+r*m.sin(t))
    for j in range(20):
        a,b=j*m.pi/10,(j+1)*m.pi/10
        if not j%2:rod(flat,wheel(22,a),wheel(212,a),3.7,shade)
        for r in (90,193):rod(flat,wheel(r,a),wheel(r,b),2.7,shade)
        blade=[wheel(84,a,-10),wheel(249,a-.019,-17),wheel(249,b-.032,11),wheel(84,b-.09,7)]
        for poly in (blade,blade[::-1]):face(flat,poly,(.53,.61,.62) if j%3 else (.48,.49,.43))
    rod(flat,(x,y-126,top),(x,y-58,top),38,rust,24)
    rail(flat,(x,y,top),(x+345,y+189,top+22),9,9,shade)
    panel(flat,[(x+206,top-5),(x+351,top-30),(x+367,top+105),(x+230,top+58)],y+176,5,rust)
    x,y=1630,2224
    z=ground(-y,-x)
    pole(x,y,z-115,391,153,zinc,iron,40)
    for dz in (13,263,280):pole(x,y,z+dz,9,158,shade,n=40)
    pole(x,y,z+287,51,160,zinc,iron,40,21)
    pole(x,y,z+338,12,26,shade,n=20)
    section('Windmill',(x,y,z))
    # Telegraph follows the bends instead of cutting through the bush.
    poles=[(-932,-1098),(334,-2231),(1185,-3710),(2155,-5341),(2680,-6854),(2850,-8538),(2841,-10151),(2880,-11641)]
    prev=None
    for n,e in poles:
        x,y,z=pt(n,e)
        pole(x,y,z-44,699,14,walnut,timber,14,9)
        box(timber,x,y,z+602,15,195,17,honey)
        for s in (-1,1):
            pole(x,y+s*75,z+607,21,7,teal,n=8)
            rail(timber,(x,y,z+528),(x,y+s*66,z+600),7,6,warm)
            if prev:
                def wire(t):
                    return plus(plus(mul(prev,1-t),mul((x,y,z),t)),(0,75*s,621-315*t*(1-t)))
                for j in range(16):rod(flat,wire(j/16),wire((j+1)/16),1.25,black,5)
        prev=(x,y,z)
    section('Line')
    # Break the otherwise straight grading boundary with ground-cover clumps along the verges.
    foliage,=u.GameplayStatics.get_all_actors_of_class(w,u.InstancedFoliageActor)
    tufts=[c.static_mesh for c in foliage.get_components_by_class(u.InstancedStaticMeshComponent)
           if c.static_mesh and c.static_mesh.get_name().startswith('SM_GrassTree')]
    for code,d in [('US',-1),('EU',1)]:
        n,e,z=sites[code]
        for j in range(58):
            sign=1 if j%2 else -1
            if j<32:
                x,y=n+sign*rng.uniform(20.3,24.7),e+rng.uniform(-22,22)
            else:
                x,y=n+sign*rng.uniform(8.7,21),e-d*rng.uniform(20.4,28.2)
            a=place(rng.choice(tufts),V(x*100,y*100,ground(x*100,y*100)-5),code+' Verge '+str(j))
            size=rng.uniform(.24,.62)
            a.set_actor_scale3d(V(size,size,size))
            a.set_actor_rotation(u.Rotator(0,0,rng.uniform(0,360)),False)
            a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

main()
