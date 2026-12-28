"""Water on stone, with the short cave impulse recorded for Electric Dreams.

Use an independent submix for the return. The original effect, impulse
response, sample mix and master output stay untouched.
"""
from array import array
from math import exp,sin,tau
from random import Random
import wave
from Water import springs

AUDIO="/Game/Vale/Sound/"
PRESET=AUDIO+"FX_FaultReturn"
SUBMIX=AUDIO+"SUB_Greywash"
SOURCE="/Game/Audio/Effects/Reverb_Convolution_FullCave"
RESPONSE="/Game/Audio/Effects/IRs/IR_B7_AmbCaveShort_TS_IR"


def water(file):
    """Irregular impacts and short pitched air bubbles at two scales."""
    rate=48000
    n=21*rate
    rng=Random(235176)
    samples=array("f",[0.])*n
    elapsed=.043
    while elapsed<21.:
        start=int(elapsed*rate)
        # A few millimetres of air, excited by the trailing drop.
        r=rng.uniform(.00104,.0036)
        freq=3.24/r
        tone=rng.uniform(.088,.21)
        silt=rng.uniform(.08,.171)
        wet=filtered=0.
        for i in range(int(.19*rate)):
            t=i/rate
            m=(start+i)%n
            wet+=.36*(rng.uniform(-1.,1.)-wet)
            filtered+=.084*(wet-filtered)
            spray=(wet-filtered)*exp(-t*160.)+filtered*.56*exp(-t*46.)
            phase=tau*freq*(1.+3.45*t)*t
            bell=sin(phase)+.36*sin(1.594*phase+.3)
            samples[m]+=(1.-exp(-t*2160.))*(silt*spray+tone*bell*exp(-t*135.))
        elapsed+=rng.uniform(.126,1.35) if rng.random()>.43 else rng.uniform(.048,.22)
    with wave.open(str(file),"wb") as w:
        w.setparams((1,2,rate,n,"NONE","not compressed"))
        w.writeframes(array("h",(round(max(-.97,min(.97,k))*32767) for k in samples)).tobytes())


def check():
    from common import load
    sub=load(SUBMIX)
    preset=load(PRESET)
    effect,=sub.get_editor_property("submix_effect_chain")
    assert effect==preset
    assert not sub.get_editor_property("parent_submix")
    assert preset.get_editor_property("impulse_response")==load(RESPONSE)
    settings=preset.get_editor_property("settings")
    assert not settings.get_editor_property("bypass")
    dry=settings.get_editor_property("dry_volume_db")
    wet=settings.get_editor_property("wet_volume_db")
    assert dry<=-90. and abs(wet)<.01
    return dict(submix=SUBMIX,source=SOURCE,preset=PRESET,impulse=RESPONSE,dry_db=dry,wet_db=wet)


def effect(refresh=False):
    import unreal as u
    from common import LIB,backup,load,new,save,log
    source=load(SOURCE)
    ir=source.get_editor_property("impulse_response")
    log(f"Real-time convolution source {source.get_class().get_name()}, IR {ir}")
    if LIB.does_asset_exist(PRESET):
        preset=load(PRESET)
        if refresh:
            backup(PRESET)
    else:
        preset=LIB.duplicate_loaded_asset(source,PRESET)
        refresh=True
    if refresh:
        preset.modify()
        preset.set_editor_property("impulse_response",load(RESPONSE))
        params=preset.get_editor_property("settings")
        params.set_editor_properties(dict(wet_volume_db=0.,dry_volume_db=-96.,bypass=False))
        preset.set_editor_property("settings",params)
        save(preset)
    mix,edit=new(SUBMIX,u.SoundSubmix,u.SoundSubmixFactory,refresh=refresh)
    if edit:
        mix.set_editor_properties(dict(submix_effect_chain=[preset],auto_disable=True,auto_disable_time=3.))
        save(mix)
    return check()


def beds(t,bed):
    """The upper rockfall and the open spill have different acoustic depth."""
    for k,s in springs.sockets(t).items():
        bed("Jet","Falls",s.impact,.275 if k=="Greywash" else .344,s.width,16.,1.16)
        bed("Jet","Trickle3",s.lip,.51,1.44,12.,1.24)
        if k=="Greywash":
            for along,v,pitch in ((3.45,-1.34,.83),(14.6,2.38,1.13),(26.87,-1.44,.95)):
                xyz=(*s.xy(along,v),s.level(along,v)+.65)
                bed("Seep","Thread",xyz,.77,.94,9.7,pitch)
