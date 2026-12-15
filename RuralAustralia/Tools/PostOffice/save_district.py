import unreal as u
w=u.EditorLoadingAndSavingUtils.load_map('/Game/RuralAustralia/Maps/RuralAustralia_Example_01')
assert w
l,=u.GameplayStatics.get_all_actors_of_class(w,u.Landscape)
l.modify()
l.force_layers_full_update()
sub=u.get_editor_subsystem(u.LandscapeEditorSubsystem)
assert len(sub.get_heightmap_data(l,''))==1021**2
assert u.EditorLoadingAndSavingUtils.save_packages([w.get_outer()],False)
u.log('RA_POST Saved district landscape after shader compilation')
