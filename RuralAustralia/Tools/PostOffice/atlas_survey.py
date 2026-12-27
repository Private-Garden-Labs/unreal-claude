"""Survey merged terrain, vegetation, river and road surfaces for the in-game atlas."""
import unreal as u, os, sys, json
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
import district_plan as plan
sub=u.get_editor_subsystem(u.LandscapeEditorSubsystem)
folder=os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()),'PostOffice')
for i,name in enumerate(('Example_01','Example_02','Example_03','Content')):
    if i and '-CatchmentOnly' in u.SystemLibrary.get_command_line():break
    w=u.EditorLoadingAndSavingUtils.load_map('/Game/RuralAustralia/Maps/RuralAustralia_'+name)
    path=os.path.join(folder,'Atlas'+str(i))
    land,=u.GameplayStatics.get_all_actors_of_class(w,u.Landscape)
    loc=land.get_actor_location()
    scale=land.get_actor_scale3d()
    res=sub.get_landscape_resolution(land)
    sub.export_heightmap_to_file(land,'',path+'.r16')
    layers=[]
    for n in land.get_target_layer_names():
        short=str(n).split('_')[-1]
        if short in ('Dirt','Roadside','Sand','River','Rock'):
            sub.export_weightmap_to_file(land,'',n,path+short+'.r8')
            layers.append(short)
    trees=[]
    features=[]
    for a in u.GameplayStatics.get_all_actors_of_class(w,u.Actor):
        if isinstance(a,u.InstancedFoliageActor):
            for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
                if not c.static_mesh or not c.static_mesh.get_name().startswith('SM_Tree_'):continue
                for j in range(c.get_instance_count()):
                    p=c.get_instance_transform(j,True).translation
                    trees.append([round(p.x/100,2),round(p.y/100,2)])
        if isinstance(a,u.StaticMeshActor) and a.static_mesh_component.static_mesh:
            mesh=a.static_mesh_component.static_mesh.get_name()
            p,r=a.get_actor_bounds(False)
            if mesh.startswith('SM_Tree_'):trees.append([round(p.x/100,2),round(p.y/100,2)])
            elif i or 'Ridge' in mesh or 'Cliff' in mesh:features.append((mesh,round(p.x/100,1),round(p.y/100,1),round(r.x/100,1),round(r.y/100,1),round(p.z/100,1)))
    data=dict(n=res.x,origin=loc.z,scale=scale.z,extent=-loc.x/100,trees=trees,features=features,layers=layers)
    if i==0:data.update(sites=plan.sites,routes=plan.routes)
    if not i and any(a.actor_has_tag('Catchment4') for a in u.GameplayStatics.get_all_actors_of_class(w,u.TargetPoint)):
        from catchment_plan import rows,shore,source,sea
        data['water']=dict(source=source,level=sea,stations=list(rows.values()),coast=[shore(n) for n in range(-510,511)])
    with open(path+'.json','w') as f:json.dump(data,f)
    u.log('RA_POST '+str((i,res,len(trees),len(features),str(land.get_target_layer_names()),layers)))
