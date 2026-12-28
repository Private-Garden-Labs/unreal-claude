"""Short mono calls for the same creatures rendered by the local wildlife system.

Original procedural audio. Ewes and lambs share a pulse train, jaw envelope
and tract response, with different resonances and breath pressure. Swift calls
run from a rising scream to a very short pulsed trill. No recordings or speech.
"""
from array import array
from math import cos, exp, pi, sin, sqrt, tau, tanh, log10
from pathlib import Path
from random import Random
import sys
import wave
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from landform import OUT, ramp

RATE=24000
COUNT=3
CUES=("Ewe","Lamb","Swift")
ROOT="/Game/Vale/Sound/Animals/"


def throat(source,frequency,width):
    """Time domain bandpass with a small time-varying frequency shift."""
    acc=prior=0.
    q=exp(-pi*width/RATE)
    for x,f in zip(source,frequency):
        prev=acc
        acc=x+(2.*cos(tau*f/RATE)*acc-q*prior)*q
        yield (acc-prior)*.5*(1.-q)
        prior=prev


def bleat(j,young):
    rng=Random((801 if young else 1291)+23*j)
    seconds=(.698,.554,.821)[j] if young else (1.048,.836,1.187)[j]
    f0=(338.,387.,315.)[j] if young else (158.,133.,188.)[j]
    color=(1.34 if young else .99)*rng.uniform(.941,1.065)
    phase=mod=noise=prev=0.
    amplitude=[]
    source=[]
    gap=[]
    opening=(.148,.237,.103)[j]
    for i in range(round(RATE*seconds)):
        t=i/RATE
        s=t/seconds
        mouth=ramp(.015,opening,s)*ramp(1.02,.58+.21*j/2,s)
        a=ramp(.00,.109,s)*ramp(1.,.79,s)
        mod+=tau/RATE*((8.12 if young else 8.82)+2.11*sin(10.*t+j)+.66*sin(27.*t)-1.65*s)
        quiver=sin(mod+.49*sin(mod))
        voice=.89+.154*ramp(.06,.27,s)-.276*ramp(.72,1.05,s)+.073*sin(s*5.7+j*.83)
        voice+=.053*quiver*ramp(.0,.37,s)+.016*sin(19*t+.24*sin(49.*t))
        err=rng.uniform(-1.,1.)
        noise+=.039*(err-noise)
        frequency=f0*(voice+.156*noise+.066*err+.034*sin(122.*t+j))
        phase=(phase+frequency/RATE)%1.
        # Abrupt closure of the glottis carries energy through the formants.
        opened=.51+.114*mouth+.03*noise
        p=phase/opened
        pulse=(1.-cos(tau*p**3.8))*.5 if p<1. else 0.
        air=(.016+.039*pulse+.12*(1.-a))*err
        source.append((pulse-prev)*1.23+.082*pulse+.071*sin(tau*phase)+.757*air)
        prev=pulse
        amplitude.append(a*(.68+.21*quiver+.125*sin(t*22+j)+.128*noise)*(.63+.36*mouth))
        gap.append(mouth)
    bands=((395.,706.,123.,.86),(1169.,1582.,137.,.87),(1875.,2377.,191.,.61),
           (2859.,3208.,181.,.41),(3787.,4152.,303.,.135))
    mix=[.0091*x for x in source]
    for closed,wide,bw,gain in bands:
        f=(color*(closed+v*(wide-closed)) for v in gap)
        for i,b in enumerate(throat(source,f,bw*color)):
            mix[i]+=gain*b
    return [tanh(9.4*y)*a for y,a in zip(mix,amplitude)]


def swift(j):
    rng=Random(8823+j)
    seconds=(.64,.77,.482)[j]
    pitch=(2170.,2126.,2320.)[j]
    phase=pulse=trill=0.
    for i in range(round(seconds*RATE)):
        t=i/RATE
        s=t/seconds
        rasp=ramp(.51,.89,s)
        f=pitch*(.73+.31*ramp(-.13,.37,s)+.027*sin(.83+s*10)-.121*ramp(.67,1.,s))
        pulse+=tau*(165.+33.*sin(4.6*s)+27.*s)/RATE
        trill+=tau*(25.+14.*s)/RATE
        phase+=tau*(f+41.*sin(pulse)+89.*rasp*sin(trill)+rng.uniform(-30.,30.))/RATE
        texture=.24*sin(phase)+sin(2.*phase+.06*sin(pulse))+.21*sin(3.*phase)
        texture+=rng.uniform(-.24,.24)
        yield texture*ramp(0.,.17,s)*ramp(1.,.61,s)*(.71+.27*sin(pulse))*(1.-rasp*(.52+.47*sin(trill)))


def name(kind,j):
    return "S_"+kind+"_"+str(j+1)


def generate(kind,j):
    data=list(swift(j) if kind=="Swift" else bleat(j,kind=="Lamb"))
    peak=max(abs(x) for x in data)
    goal=.37 if kind=="Swift" else .63
    assert peak>.02 and len(data)>.35*RATE
    samples=array("h",(int(round(x*goal*32767/peak)) for x in data))
    out=OUT/"Inputs"/"Animals"/(name(kind,j)+".wav")
    out.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(out),"wb") as w:
        w.setparams((1,2,RATE,len(samples),"NONE","not compressed"))
        w.writeframes(samples.tobytes())
    rms=20.*log10(sqrt(sum((v/32768.)**2 for v in samples)/len(samples)))
    assert max(map(abs,samples))<31000 and -32.<rms<-11.
    print(out.stem,"seconds",len(data)/RATE,"dBFS",round(rms,1))
    return out


def author(check=False,refresh=False):
    import unreal as u
    from common import LIB,TOOLS,load,save,backup
    for kind in CUES:
        for i in range(COUNT):
            path=ROOT+name(kind,i)
            if not check and (refresh or not LIB.does_asset_exist(path)):
                backup(path)
                task=u.AssetImportTask()
                task.set_editor_properties(dict(filename=str(generate(kind,i)),
                    destination_path=ROOT.rstrip("/"),destination_name=name(kind,i),
                    automated=True,replace_existing=True,save=False))
                TOOLS.import_asset_tasks([task])
                track=load(path)
                track.modify()
                track.set_editor_property("looping",False)
                save(track)
            track=load(path)
            assert not track.get_editor_property("looping")
            assert isinstance(track,u.SoundWave) and track.get_editor_property("num_channels")==1
            assert .35<track.get_editor_property("duration")<1.21


if __name__=="__main__":
    for kind in CUES:
        for i in range(COUNT):
            generate(kind,i)
