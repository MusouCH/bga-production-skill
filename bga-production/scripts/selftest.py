"""Portable offline smoke test. Uses one second of zero samples and an original 3D study."""
from pathlib import Path
import argparse,json,subprocess as sp,sys,wave
import numpy as np
from analyze import rhythm
from produce import run
from verify import verify
from PIL import Image, ImageChops

def test(out):
    out.mkdir(parents=True,exist_ok=False)
    # Unit-test the timing estimator with event indices only. No music or waveform is synthesized.
    features=np.zeros(2100)
    ids=np.arange(30,2100,100)
    features[ids]=1
    _,grid=rhythm(features,np.arange(len(features))*.005,ids)
    if not grid or abs(grid["bpm"]-120)>.2:raise ValueError("Timing unit test failed")
    with wave.open(str(out/"silence.wav"),"wb") as w:
        w.setparams((1,2,48000,0,"NONE",""))
        w.writeframes(bytes(96000))
    timing=out/"timing"
    sp.run([sys.executable,str(Path(__file__).with_name("analyze.py")),str(out/"silence.wav"),str(timing),"--fps","12"],check=True)
    info=json.loads((timing/"timing.json").read_text())
    if info["attacks"] or info["provisional_grid"]:raise ValueError("Silence created spurious pulses")
    (timing/"cues.csv").write_text("second,camera,event\n0,Camera,approach\n0.487,Side,reveal\n")
    job=out/"demo.json"
    cfg=dict(demo=True,timing="timing",output="renders",width=256,height=144,samples=1,
             preview_size=[192,108],threads=3,bench_starts=[1,7],burst=2,keyframes=[1,6,7,12],preset="veryfast")
    job.write_text(json.dumps(cfg,indent=2))
    for mode in ("bake","contact","bench","render"):run(job,mode)
    picture=next(out.glob("renders/*/picture.mp4"))
    folder=picture.parent
    with Image.open(folder/"00000006.png") as a, Image.open(folder/"00000007.png") as b:
        if not ImageChops.difference(a,b).getbbox():raise ValueError("Camera cut did not change image")
    if json.loads((folder/"render.json").read_text())["new_frames"]!=8: raise ValueError("Benchmark not reused")
    sp.run(["ffmpeg","-v","error","-nostdin","-i",str(out/"silence.wav"),"-c:a","aac",str(out/"silent.m4a")],check=True)
    sp.run(["ffmpeg","-v","error","-nostdin","-i",str(picture),"-i",str(out/"silent.m4a"),"-c","copy",str(out/"muted.mp4")],check=True)
    verify(out/"muted.mp4",timing,out/"silent.m4a",folder/"render.csv",True)
    print("PASS. See",picture)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_directory",type=Path)
    test(p.parse_args().new_directory.resolve())

