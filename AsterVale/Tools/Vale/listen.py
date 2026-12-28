"""Audit only the offline Unreal mixer bounces produced by Review.ps1 -Bounce.

Read PCM directly. Report sample peak and unweighted RMS in dB relative to full
scale, not perceptual loudness. A session must have every expected fresh take.
"""
from array import array
from datetime import datetime
import argparse
import hashlib
import json
from math import log10, sqrt
from pathlib import Path
import re
import sys
import wave
sys.dont_write_bytecode=True
from frames import session


def level(amount):
    return round(20.*log10(max(1.e-6,amount/32768.)),2)


def statistics(samples):
    if not samples:
        raise ValueError("No audio")
    n=len(samples)
    power=sum(v*v for v in samples)
    return dict(peak_dbfs=level(max(abs(min(samples)),max(samples))),rms_dbfs=level(sqrt(power/n)),
                clip_samples=sum(v>=32766 or v<=-32767 for v in samples),
                dc=sum(samples)/(32768*n))


def measure(path):
    with wave.open(str(path),"rb") as wav:
        if wav.getsampwidth()!=2 or wav.getcomptype()!="NONE":
            raise ValueError(f"{path} requires 16-bit PCM")
        rate,n,c=wav.getframerate(),wav.getnframes(),wav.getnchannels()
        if not n or not rate or not c:
            raise ValueError(f"Empty recording {path}")
        data=array("h",wav.readframes(n))
    if sys.byteorder!="little":
        data.byteswap()
    assert len(data)==n*c
    record=statistics(data)
    if c>=2:
        left,right=data[::c],data[1::c]
        record["channels_rms"]=[statistics(v)["rms_dbfs"] for v in (left,right)]
        record["side_dbfs"]=level(.5*sqrt(sum((l-r)**2 for l,r in zip(left,right))/n))
        record["stereo"]=any(a!=b for a,b in zip(left,right))
    # Relative energy above ~3 kHz helps identify when wind, water or
    # filtered room tones are almost indistinguishable by gain alone.
    channel=data[::c]
    slow=fast=0.
    low=mid=high=0.
    for value in channel:
        slow+=min(.96,940./rate)*(value-slow)
        fast+=min(.96,15100./rate)*(value-fast)
        low+=slow*slow
        mid+=(fast-slow)**2
        high+=(value-fast)**2
    record.update(duration=round(n/rate,4),rate=rate,channels=c,
                  bands_dbfs=[level(sqrt(v/n)) for v in (low,mid,high)],
                  sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return record


def check(directory):
    run=json.loads((directory/"Run.json").read_text(encoding="utf-8-sig"))
    assert run.get("audio") and run.get("bounce"),"Use Review.ps1 -Bounce"
    log=(directory/"Game.log").read_text(encoding="utf-8-sig",errors="replace")
    assert "VALE_RUN PASS" in log
    begun=datetime.fromisoformat(run["started"]).timestamp()
    clips=re.findall(r"VALE_MIX (Vale_(?:Ear|Front|Herd|Room|Swim)_\d+) palette ([^\r\n]+)",log)
    expected=9 if "-ValeWeather" in run["tests"] else 8 if "-ValeTour" in run["tests"] else 2 if "-ValeFlock" in run["tests"] else 1
    chamber="-ValeChamber" in run["tests"]
    if chamber:
        expected=5
    assert len(clips)==len(set(name for name,_ in clips))==expected,clips
    results={}
    failures=[]
    for name,palette in clips:
        path=directory/(name+".wav")
        assert path.stat().st_mtime+1>=begun, path
        stat=measure(path)
        results[name]=dict(stat,palette=palette)
        print(name,palette,stat["duration"],"s",stat["rms_dbfs"],"dB RMS",stat["peak_dbfs"],
              "dB peak",stat["bands_dbfs"],stat.get("side_dbfs","mono"),"dB side")
        if stat["duration"]<4 or stat["clip_samples"]>5 or stat["rms_dbfs"]< -78. or abs(stat["dc"])>.025:
            failures.append(name+" level, duration or DC")
    if len({s["sha256"] for s in results.values()})!=len(results):
        failures.append("duplicate clips")
    if not any(s.get("stereo") for s in results.values()):
        failures.append("no spatial variation")
    if "-ValeRiverCheck" in run["tests"]:
        take=log.split("VALE_MIX Vale_Swim_01")[0]
        cues=re.findall(r"ValeWater cue=(\w+) drive=([\d.]+) cycle=([\d.]+) depth_cm=([\d.]+)",take)
        if results.get("Vale_Swim_01",{}).get("duration",0)<10:
            failures.append("missing full river and lake recording")
        if sum(kind=="dive" for kind,*_ in cues)!=1 or not any(kind=="stroke" for kind,*_ in cues):
            failures.append("expected surface strokes and one dive")
        for kind,drive,cycle,depth in cues:
            if kind=="stroke" and (float(drive)<.18 or not .25<=float(cycle)<=.36 or float(depth)>22):
                failures.append("splash outside active surface catch")
            if kind=="dive" and float(depth)<33:
                failures.append("bubbles too near the surface")
        print("Swim cues",cues)
    if expected==8 and len({s["palette"] for s in results.values()})<2:
        failures.append("Soundscape state did not change")
    if chamber:
        attenuation=re.findall(r"VALE_ROOM (\d+) exposure ([\d.]+) send ([\d.]+) isolated (\d)",log)
        if (len(attenuation)!=5 or [int(v[0]) for v in attenuation]!=list(range(1,6))
                or [int(v[3]) for v in attenuation]!=[0,0,0,1,0]):
            failures.append("chamber survey missing")
        else:
            for label,sky,gain,wet in attenuation:
                indoors=int(label) in (3,4)
                if (indoors and float(gain)<.57) or (not indoors and float(gain)>.11):
                    failures.append(f"unexpected cave send at {label}")
        if results["Vale_Room_04"]["palette"]!="Convolution":
            failures.append("no isolated impulse return")
    output=directory/"Audio.json"
    output.write_text(json.dumps(dict(run=run,clips=results,findings=failures),indent=2),encoding="utf-8")
    if failures:
        raise ValueError(failures)
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names",nargs="+")
    for name in parser.parse_args().names:
        check(session(name))
