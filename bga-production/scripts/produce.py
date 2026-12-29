"""CPU preview, timing benchmark, resumable render and delivery checks. Run from a project directory."""
import argparse,csv,hashlib,json,math,subprocess as sp,time,statistics
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw
from verify import verify

here=Path(__file__).resolve().parent
def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""):h.update(chunk)
    return h.hexdigest()

def run(job,mode):
    cfg=json.loads(job.read_text(encoding="utf8"))
    base=job.resolve().parent
    def resolve(k):return (base/cfg[k]).resolve()
    source=resolve("timing")
    info=json.loads((source/"timing.json").read_text())
    if cfg.get("audio") and not resolve("audio").is_file():raise FileNotFoundError(resolve("audio"))
    if cfg.get("audio") and info.get("source_sha256") and digest(resolve("audio"))!=info["source_sha256"]:
        raise ValueError("Timing belongs to different audio. Analyze this input in a new folder.")
    cfg.update({k:info[k] for k in ("fps","frames","seconds")})
    fps,n=cfg["fps"],cfg["frames"]
    if n<1 or fps<1:raise ValueError("Empty timeline")
    with (source/"cues.csv").open(encoding="utf-8-sig") as f:shots=list(csv.DictReader(f))
    prev=0
    for shot in shots:
        i=1+round(float(shot["second"])*fps)
        if not prev<i<=n:raise ValueError("Cuts must increase by at least one frame and remain in range")
        shot["frame"]=prev=i
    if not shots or shots[0]["frame"]!=1: raise ValueError("First shot must begin at zero")
    cfg["shots"]=shots
    if cfg.get("moves"):
        with resolve("moves").open(encoding="utf-8-sig") as f:cfg["poses"]=list(csv.DictReader(f))
    cfg["pulse"]=str(source/"pulse.csv")
    if mode=="contact":
        cfg["width"],cfg["height"]=cfg.get("preview_size",[640,360])
        cfg["samples"]=min(cfg["samples"],2)
    if any(int(cfg[k])<1 for k in ("width","height","samples")) or cfg["width"]%2 or cfg["height"]%2:raise ValueError("Use positive samples and even dimensions")
    blender=["blender","--factory-startup","-b"]
    fingerprint=[digest(here/"blender_stage.py"),digest(here/"produce.py")]
    if not cfg.get("demo"):
        blend=resolve("blend")
        fingerprint.append(digest(blend))
        blender.append(str(blend))
    if cfg.get("pulse_light"):fingerprint.append(digest(cfg["pulse"]))
    fingerprint.append(json.dumps(cfg,sort_keys=True))
    key=hashlib.sha256(str(fingerprint).encode()).hexdigest()[:16]
    folder=resolve("output")/key
    folder.mkdir(exist_ok=True,parents=True)
    print("Cache",folder,flush=True)
    if mode=="bake":
        wanted=[]
    elif mode=="contact":
        wanted=cfg.get("keyframes") or sorted(set(1+round((n-1)*i/7) for i in range(8)))
    elif mode=="bench":
        starts=cfg.get("bench_starts") or [1,n//2+1,max(1,n-fps+1)]
        wanted=sorted(set(i for start in starts for i in range(start,min(n+1,start+cfg.get("burst",8)))))
    else:
        wanted=list(range(1,n+1))
    if any(i<1 or i>n for i in wanted): raise ValueError("Preview frame outside timeline")
    def image(i):return folder/f"{i:08d}.png"
    completed=set()
    if (folder/"render.csv").is_file():
        with (folder/"render.csv").open(encoding="utf8") as f:
            completed={int(row[0]) for row in csv.reader(f) if len(row)==3}
    missing=[i for i in wanted if i not in completed or not image(i).is_file()]
    cfg["frame_list"]=missing
    spec=folder/"job.json"
    spec.write_text(json.dumps(cfg,indent=2,ensure_ascii=False),encoding="utf8")
    start=time.monotonic()
    if mode=="bake" or missing:
        with (folder/"blender.log").open("a") as log:
            sp.run(blender+["-t",str(cfg.get("threads",0)),"--python-exit-code","1","-P",str(here/"blender_stage.py"),"--",str(spec),str(folder),mode],stdout=log,stderr=sp.STDOUT,check=True)
    wall=time.monotonic()-start
    if mode=="bake":
        print(folder/"timeline.blend")
        return
    if not wanted:raise ValueError("No requested frames")
    if mode=="contact":
        sheet=Image.new("RGB",(960,296*math.ceil(len(wanted)/2)),"#171a1f")
        draw=ImageDraw.Draw(sheet)
        for j,i in enumerate(wanted):
            x,y=j%2*480,j//2*296
            with Image.open(image(i)) as im:sheet.paste(ImageOps.pad(im,(476,268),color="black"),(x,y))
            draw.text((x+6,y+270),f"F{i:05d}   {(i-1)/fps:.3f}s",fill="white")
        sheet.save(folder/"contact.jpg",quality=94)
        print(folder/"contact.jpg")
        return
    with (folder/"render.csv").open(encoding="utf8") as file:
        actual={int(i):(name,float(cost)) for i,name,cost in csv.reader(file)}
    for i in wanted:
        shot=next(s for s in reversed(shots) if s["frame"]<=i)
        if i not in actual or actual[i][0]!=shot["camera"]:raise ValueError(f"Check frame and render log at {i}")
    enc=["ffmpeg","-v","error","-nostdin","-y","-framerate",str(fps),"-f","image2pipe","-vcodec","png","-i","-","-an","-c:v","libx264","-pix_fmt","yuv420p","-preset",cfg.get("preset","fast"),"-crf",str(cfg.get("crf",17)),"-movflags","+faststart"]
    t=time.monotonic()
    output=folder/("benchmark.mp4" if mode=="bench" else "picture.mp4")
    with sp.Popen(enc+[str(output)],stdin=sp.PIPE) as proc:
        for i in wanted:proc.stdin.write(image(i).read_bytes())
        proc.stdin.close()
        if proc.wait():raise RuntimeError("Video encode failed")
    elapsed=time.monotonic()-t
    costs=[actual[i][1] for i in wanted]
    speed=(sum(costs)+elapsed)/len(costs)
    overhead=max(0,wall-sum(actual[i][1] for i in missing)) if missing else 0
    report=dict(startup_estimate_s=round(overhead,2),selected=len(wanted),new_frames=len(missing),render_process_s=round(wall,3),encode_s=round(elapsed,3),
                measured_frame_fps=round(1/speed,3),p90_render_s=sorted(costs)[math.ceil(.9*len(costs))-1],
                forecast_s_with_30pct_reserve=round(overhead+n*speed*1.3,2),
                estimated_png_MiB=round(n*statistics.mean(image(i).stat().st_size for i in wanted)/1048576,2))
    print(json.dumps(report))
    (folder/(mode+".json")).write_text(json.dumps(report,indent=2))
    if mode=="bench":return
    master=folder/"master.mp4"
    audio=resolve("audio") if cfg.get("audio") else None
    if audio:
        if not audio.is_file():raise FileNotFoundError(audio)
        sp.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(output),"-protocol_whitelist","file,pipe","-i",str(audio),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","copy" if cfg.get("copy_aac") else "aac","-b:a","256k","-map_metadata","-1","-movflags","+faststart",str(master)],check=True)
    else:
        master=output
    verify(master,source,audio,folder/"render.csv",bool(cfg.get("copy_aac")))
    print("Delivered",master)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path)
    p.add_argument("mode",choices=["bake","contact","bench","render"])
    args=p.parse_args()
    run(args.job,args.mode)

