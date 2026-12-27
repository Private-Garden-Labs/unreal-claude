"""Synthesize seamless mono field loops, then place spatial emitters along the surveyed water."""
import unreal as u
import sys, random, wave, array
from pathlib import Path
sys.path.insert(0,u.Paths.convert_relative_path_to_full(u.Paths.project_dir())+'/Tools/PostOffice')
from catchment_plan import *
from district_plan import level
folder=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'PostOffice'
rate=24000

def make(kind):
    rng=random.Random(kind)
    sea=kind=='Surf'
    stream=kind=='Riffles'
    span=(19 if sea else 11)*rate
    out=[0.]*(span+rate)
    low=mid=high=deep=gust=0
    for i in range(len(out)):
        if i%48==0:
            t=i/rate
            gust=.985*gust+.015*rng.uniform(-1,1)
            if sea:
                crest=(t/6.33+.068*sin(t*.99))%1
                power=.23+.71*smooth(.06,.32,crest)*smooth(.99,.33,crest)+.26*gust
            else:power=.79+.08*sin(t*3.1)+.8*gust
        noise=rng.uniform(-1,1)
        deep+=.021*(noise-deep)
        low+=.077*(noise-low)
        mid+=.27*(noise-mid)
        high+=.72*(noise-high)
        if stream:out[i]=power*((mid-low)*.12+(high-mid)*.06+low*.06)
        elif sea:out[i]=power*(deep*.67+low*.13+mid*.049+power*(high-mid)*.105)
        else:out[i]=power*(deep*.58+low*.22+mid*.14+(noise-high)*.28)
    for i in range(rate):out[i]=mix(out[span+i],out[i],smooth(0,rate,i))
    pcm=array.array('h',(round(max(-.99,min(.99,x))*32767) for x in out[:span]))
    name='S_Wattle'+kind
    path=folder/(name+'.wav')
    with wave.open(str(path),'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm.tobytes())
    task=u.AssetImportTask()
    task.filename=str(path)
    task.destination_name=name
    task.destination_path='/Game/PostOffice'
    task.automated=True
    task.replace_existing=True
    task.save=True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    track=u.load_asset('/Game/PostOffice/'+name)
    assert track
    track.modify()
    track.set_editor_property('looping',True)
    assert u.EditorAssetLibrary.save_loaded_asset(track,False)
    u.log('RA_WATER Loop '+kind+' '+str(track.get_editor_property('duration')))
    return track

def install(world):
    editor=u.get_editor_subsystem(u.EditorActorSubsystem)
    label='River sound '
    old=[a for a in u.GameplayStatics.get_all_actors_of_class(world,u.AmbientSound) if a.get_actor_label().startswith(label)]
    if old:editor.destroy_actors(old)
    rng=random.Random(73689)
    def speaker(track,n,e,z,volume,radius,reach):
        a=editor.spawn_actor_from_class(u.AmbientSound,u.Vector(n*100,e*100,z*100))
        a.set_actor_label(label+track.get_name()+' '+str(round(n))+' '+str(round(e)))
        c=a.get_component_by_class(u.AudioComponent)
        settings=c.get_editor_property('attenuation_overrides')
        settings.set_editor_property('attenuation_shape_extents',u.Vector(radius*100,0,0))
        settings.set_editor_property('falloff_distance',reach*100)
        settings.set_editor_property('spatialize',True)
        settings.set_editor_property('non_spatialized_radius_start',radius*140)
        settings.set_editor_property('non_spatialized_radius_end',radius*85)
        c.set_editor_property('attenuation_overrides',settings)
        c.set_editor_property('override_attenuation',True)
        c.set_editor_property('sound',track)
        c.set_editor_property('auto_activate',True)
        c.set_editor_property('volume_multiplier',volume)
        c.set_editor_property('pitch_multiplier',rng.uniform(.89,1.08))
    tracks={kind:make(kind) for kind in ('Riffles','Falls','Surf')}
    for e in range(-339,306,18):
        mid,w,z,_=rows[e]
        speaker(tracks['Riffles'],mid,e,z,.59 if e<0 else .44,6,23)
    for e,vol,r,reach in [(-302,.18,4,26),(-250,.62,14,63),(-199,.29,8,36),(-140,.21,5,26),(-104,.17,4,23)]:
        mid,w,z,_=rows[e]
        speaker(tracks['Falls'],mid,e,z+1,vol,r,reach)
    for n in range(-427,440,43):
        speaker(tracks['Surf'],n,shore(n)+5,-1.8,.46,16,56)
if __name__=='__main__':
    world=u.EditorLoadingAndSavingUtils.load_map(level)
    install(world)
    assert u.EditorLoadingAndSavingUtils.save_packages([world.get_outer()],False)
