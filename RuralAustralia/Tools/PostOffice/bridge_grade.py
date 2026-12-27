"""Cut under the original stock-road spline without destroying the spline or its paint."""
import unreal as u, sys
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from catchment_plan import smooth, mix

def span(land,sub):
    base=list(sub.get_heightmap_data(land,land.get_edit_layers()[0].get_layer_name()))
    final=list(sub.get_heightmap_data(land,''))
    name='Drovers Crossing'
    assert all(str(l.get_layer_name())!=name for l in land.get_edit_layers())
    land.modify()
    assert land.create_edit_layer(name)
    delta=[0.]*len(final)
    for n in range(-336,-271):
        j=abs(n+304)
        for e in range(-20,11):
            i=n+510+(e+510)*1021
            r=abs(e+4)
            # Replace spline grade only under the bridge. Ease into the existing road on both sides.
            bed=mix(final[i],base[i],smooth(18,10,j)*smooth(12,7,r))
            ramp=smooth(7,10,j)*smooth(29,11,j)*smooth(9,4,r)
            delta[i]=mix(bed,245,ramp)-final[i]
    sub.set_heightmap_data(land,name,delta)
    h=list(sub.get_heightmap_data(land,''))
    assert h[206+506*1021]<0 and abs(h[217+506*1021]-245)<1

if __name__=='__main__':
    from district_plan import level
    world=u.EditorLoadingAndSavingUtils.load_map(level)
    land,=u.GameplayStatics.get_all_actors_of_class(world,u.Landscape)
    span(land,u.get_editor_subsystem(u.LandscapeEditorSubsystem))
    assert u.EditorLoadingAndSavingUtils.save_packages([world.get_outer()],False)
