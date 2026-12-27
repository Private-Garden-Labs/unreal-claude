"""Regional acoustic beds. Actual Electric Dreams assets plus weather and mill foley."""
from array import array
from math import exp, sin, tau
from pathlib import Path
from random import Random
import sys
import wave
sys.path.insert(0,str(Path(__file__).parent))

from landform import OUT, ramp

ROOT = "/Game/Vale/Sound/"
SPOT = "/Game/Audio/Aud_Source/fx_Amb_Spot/fx_amb_spot_"
META = "/Game/Audio/Metasound_Presets/sfx_Amb_"


def sound(kind):
    """Band-limited seamless layers. Keep the dry mill and rain separate for the mix."""
    if kind=="Thread":
        from Headwaters import echo
        path=OUT/"Inputs"/"S_ValeThread.wav"
        path.parent.mkdir(parents=True,exist_ok=True)
        echo.water(path)
        return path
    rate=24000
    rng=Random("Aster "+kind)
    n=rate*{"Rain":15,"Wheel":17,"Thunder":47,"Wind":23,"Lap":31,"Painter":43}[kind]
    a=array("f",[0.])*(n+rate)
    slow=low=mid=sharp=rumble=0.
    for i in range(len(a)):
        t=i/rate
        noise=rng.uniform(-1.,1.)
        slow+=.009*(noise-slow)
        low+=.032*(noise-low)
        mid+=.18*(noise-mid)
        sharp+=.65*(noise-sharp)
        if kind=="Wind":
            gust=.68+.13*sin(.72*t+.48*sin(1.34*t))+.19*sin(1.25*t)+.052*sin(4.81*t)
            a[i]=gust*(slow*.52+low*.17+mid*.036+(noise-sharp)*.018)
        elif kind=="Rain":
            a[i]=(.82+.12*sin(2.42*t))*(low*.25+mid*.12+(sharp-mid)*.045+(noise-sharp)*.054)
        elif kind=="Wheel":
            phase=(t*.517+.022*sin(1.91*t))%1.
            creak=exp(-((phase-.81)*18.)**2)
            shaft=(sin(579*t+3.1*sin(6.7*t))+.4*sin(1208*t+2.3*sin(7.*t)))*creak
            a[i]=slow*.36+mid*.014+.059*shaft+.043*(1.-phase)*sin(228.*t+sin(2.4*t))
        elif kind=="Lap":
            # Long, overlapping ripples against the planks with a short
            # hiss on the inward stroke. Quieter away from the hull.
            shore=.5+.5*sin(2.04*t+.55*sin(.78*t)+.41*sin(.53*t))
            inlet=.5+.5*sin(5.1*t+.74*sin(2.6*t))
            a[i]=(.18+.64*shore**3+.24*inlet**4)*(slow*.52+low*.17+mid*.038+(sharp-mid)*.023)
        elif kind=="Thunder":
            rumble+=.019*(slow-rumble)
            delay=t-8.
            lift=(ramp(-.4,.15,delay)*exp(-max(0.,delay)*.296)
                  +.54*ramp(2.1,2.7,delay)*exp(-max(0.,delay-2.7)*.44))
            a[i]=(rumble*3.1+slow*.83+low*.21+mid*.04)*lift*(1.+.22*sin(t*9.3)+.21*sin(t*5.2))
    if kind in ("Lap","Painter"):
        # A painter is the line between the boat and the pile. Keep the
        # squeaks scarce. Give each knock the same resonant hollow hull.
        delay=0.
        while delay<n/rate:
            delay+=rng.uniform(.24,1.08) if kind=="Lap" else rng.uniform(2.3,7.4)
            if delay+.65>=n/rate:
                break
            event=round(delay*rate)
            if kind=="Lap":
                for j in range(rng.randrange(2,7)):
                    start=event+int(rng.random()**2*.17*rate)
                    f=rng.uniform(253.,1550.)
                    decay=rng.uniform(21.,84.)
                    amplitude=rng.uniform(.012,.065)
                    for i in range(int(.22*rate)):
                        t=i/rate
                        a[start+i]+=amplitude*ramp(0.,.004,t)*exp(-t*decay)*sin(tau*f*t*(1.+.93*t))
            else:
                direction=rng.choice((-1,1))
                length=rng.uniform(.14,.41)
                pitch=rng.uniform(110.,210.)
                for i in range(int(length*rate)):
                    t=i/rate
                    p=t/length
                    phase=tau*pitch*t*(1.+direction*.14*p)+1.2*sin(73.*t)+.28*sin(188.*t)
                    chatter=.55+.23*sin(290.*t+sin(104.*t))+.22*rng.random()
                    a[event+i]+=.083*sin(3.14159*p)**2*chatter*(sin(phase)+.63*sin(phase*2.)+.19*sin(phase*4.1))
                start=event+int(length*.86*rate)
                for i in range(int(.22*rate)):
                    t=i/rate
                    a[start+i]+=.123*exp(-31.*t)*(sin(tau*87*t)+.51*sin(tau*228*t)+.23*sin(tau*389*t)
                                                    +rng.uniform(-1.,1.)*exp(-350.*t))
    if kind in ("Wheel","Rain"):
        step=1./(53. if kind=="Rain" else 3.5)
        for k in range(int(n/rate/step)):
            start=int((k+rng.uniform(.15,.83))*step*rate)
            if kind=="Wheel":
                f,seconds=rng.uniform(68,139),.21
                gain=.22 if k%4==0 else .085
            else:
                f,seconds=rng.uniform(550,3400),rng.uniform(.01,.048)
                gain=rng.uniform(.01,.082)
            for i in range(round(rate*seconds)):
                t=i/rate
                a[start+i]+=gain*exp(-5.*t/seconds)*(sin(tau*f*t)+.46*rng.uniform(-1.,1.))
    for i in range(rate):
        a[i]+=(a[n+i]-a[i])*ramp(rate,0,i)
    path=OUT/"Inputs"/f"S_Vale{kind}.wav"
    path.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(path),"wb") as file:
        file.setparams((1,2,rate,n,"NONE","not compressed"))
        file.writeframes(array("h",(int(max(-.97,min(.97,v))*32767) for v in a[:n])).tobytes())
    return path


def ready(kind,source=None):
    import unreal as u
    from common import LIB,TOOLS,load,save
    name="S_Vale"+kind
    path=ROOT+name
    if LIB.does_asset_exist(path):
        return load(path)
    if source:
        track=LIB.duplicate_loaded_asset(load(source),path)
    else:
        task=u.AssetImportTask()
        task.set_editor_properties(dict(filename=str(sound(kind)),destination_path=ROOT.rstrip("/"),
                                     destination_name=name,automated=True,save=False))
        TOOLS.import_asset_tasks([task])
        track=load(path)
    track.modify()
    track.set_editor_property("looping",True)
    # Continuous local beds resume as the listener approaches a different point.
    track.set_editor_property("virtualization_mode",u.VirtualizationMode.RESTART)
    return save(track)


def build(t):
    import unreal as u
    from common import place,load,log,V
    rng=Random(87)
    tracks={kind:ready(kind) for kind in ("Rain","Wind","Thunder","Wheel","Lap","Painter")}
    tracks.update({kind:ready(kind,"/Game/PostOffice/S_Wattle"+kind) for kind in ("Riffles","Falls")})
    for key,source in (("Leaves","foliage_rustle_close"),("Trickle","water_trickle1"),("Mire","puddles_close")):
        for i in range(1,4):
            tracks[key+str(i)]=ready(key+str(i),SPOT+source+f"_lp_0{i}")
    index=0
    def bed(kind,sound,xyz,level,full=0.,falloff=0.,pitch=None):
        nonlocal index
        index+=1
        actor=place(u.AmbientSound,xyz,f"Acoustic {index:03d} {kind}",tags=["Vale.Audio."+kind],folder="Audio")
        c=actor.get_component_by_class(u.AudioComponent)
        if falloff:
            controls=c.get_editor_property("attenuation_overrides")
            controls.set_editor_properties(dict(attenuation_shape_extents=V(full*100.,0.,0.),
                falloff_distance=falloff*100.,spatialize=True,
                non_spatialized_radius_start=full*128.,non_spatialized_radius_end=full*80.,
                enable_occlusion=kind=="Mill",occlusion_low_pass_filter_frequency=2300.,
                occlusion_volume_attenuation=.42,occlusion_interpolation_time=.45))
            c.set_editor_property("attenuation_overrides",controls)
            c.set_editor_property("override_attenuation",True)
        c.set_editor_properties(dict(sound=tracks[sound],auto_activate=True,volume_multiplier=level,
                                     pitch_multiplier=pitch or rng.uniform(.87,1.08)))
    bed("Rain","Rain",(0,0,10),.69)
    bed("Wind","Wind",(0,0,10),.61)
    bed("Storm","Thunder",(211,-24,172),.83,90,710)
    # Sample actual river locations and flow speeds. Avoid dropping speakers
    # every few metres in fast streams. Normalized gain follows the gauge at runtime.
    for line in t.water.stations["rivers"].values():
        previous=None
        for x,y,z,r,speed,depth in line:
            if previous and (x-previous[0])**2+(y-previous[1])**2 < (21.+.84*r)**2:
                continue
            if max(abs(x),abs(y))>=499:
                continue
            clip="Riffles" if r>=3.6 else "Trickle"+str(rng.randrange(1,4))
            bed("River",clip,(x,y,z+.23),min(.68,.27+.14*speed),r*.84,24.+r*.66)
            previous=x,y
    for drop in basin_drops():
        x,y,z=drop["pool"]
        bed("River","Falls",(x,y,z+1.8),.87,8.5,102.)
        bed("River","Trickle3",(x-2.5,y+4.5,z+.6),.61,4.,19.)
    bed("Mill","Wheel",(55.6,6.1,9.52),.92,5.3,25.,1.)
    from Hamlet.outwork import aster
    skiff,=(item for item in aster(t) if item.mesh=="Work_Skiff")
    bed("Mooring","Lap",skiff.local((.62,.50,.14)),.88,2.1,24.,1.)
    bed("Mooring","Painter",skiff.local((-.72,1.61,.39)),.69,1.6,17.,1.)
    for i,(x,y) in enumerate([(21,-122),(83,-68),(-176,-89),(-49,49),(123,39),(122,-54),
                               (-69,-135),(-111,165),(206,-8),(301,-13),(65,124),(-281,-54),
                               (15,-13),(-72,10),(28,52),(74,-27)]):
        bed("Forest","Leaves"+str(1+i%3),(x,y,t.ground(x,y)+4.8),.38,4.,53.)
    frog=load("/Game/Audio/Metasounds/sfx_Amb_Animals_Frogs_Meta")
    tracks["Frogs"]=frog
    for i,(x,y) in enumerate([(-101,86),(-81,103),(-122,80),(-156,55),(-241,54),(-128,-25)]):
        bed("Frog","Frogs",(x,y,5.98),.22,3.,27.)
        bed("Rain","Mire"+str(i%3+1),(x+3,y+1,5.6),.28,5.,24.)
    from Headwaters import echo
    tracks["Thread"]=ready("Thread")
    echo.effect()
    echo.beds(t,bed)
    log(f"Audio {index} voices with real river and forest attenuation")


def basin_drops():
    import basin
    return basin.hydrology()["falls"]


if __name__=="__main__":
    import unreal as u
    from landform import Terrain
    from Water.field import HydroField
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    build(Terrain(HydroField.load(OUT/"Aster.json")))
