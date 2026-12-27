"""Remove solid spray cards and foot IK hits on the sheet after a map reload."""
import unreal as u

def clear_surface(world):
    count=0
    for a in u.GameplayStatics.get_all_actors_of_class(world,u.StaticMeshActor):
        name=a.get_actor_label()
        if not name.startswith(('Catchment River and sea','Catchment Mist ','Catchment Distant ranges',
                                'Littoral SaltGrass ','Littoral GrassTree_')):continue
        c=a.static_mesh_component
        # The default custom body can regain QueryAndPhysics when loaded.
        # Keep the whole actor out of physics, including complex foot traces.
        a.modify()
        c.modify()
        c.set_collision_profile_name('NoCollision')
        a.set_actor_enable_collision(False)
        count+=1
    assert count>8
    u.log('RA_WATER Disabled surface collision on '+str(count)+' actors')

if __name__=='__main__':
    world=u.EditorLoadingAndSavingUtils.load_map('/Game/RuralAustralia/Maps/RuralAustralia_Example_01')
    clear_surface(world)
    assert u.EditorLoadingAndSavingUtils.save_packages([world.get_outer()],False)
