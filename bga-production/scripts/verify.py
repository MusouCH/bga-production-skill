"""Count decoded frames, inspect presentation timestamps, compare camera records and check audio."""
import argparse,csv,json,subprocess as sp
from pathlib import Path

def probe(path,*flags):
    return json.loads(sp.check_output(["ffprobe","-v","error","-protocol_whitelist","file,pipe",*flags,"-of","json",str(path.resolve())]))
def need(ok,msg):
    if not ok:raise ValueError(msg)
def packets(path):
    rows=probe(path,"-select_streams","a:0","-show_packets","-show_data_hash","sha256","-show_entries","packet=pts_time,data_hash")["packets"]
    return [(float(row["pts_time"]),row["data_hash"]) for row in rows]

def verify(movie,timing,audio=None,log=None,copy=False):
    doc=json.loads((timing/"timing.json").read_text())
    n,fps,seconds=doc["frames"],doc["fps"],doc["seconds"]
    meta=probe(movie,"-show_streams")
    v=next(s for s in meta["streams"] if s["codec_type"]=="video")
    streams=[s for s in meta["streams"] if s["codec_type"]=="audio"]
    need(v["codec_name"]=="h264" and v["pix_fmt"]=="yuv420p","Expected H.264 yuv420p")
    rows=probe(movie,"-select_streams","v:0","-show_frames","-show_entries","frame=best_effort_timestamp_time")["frames"]
    pts=[float(r["best_effort_timestamp_time"]) for r in rows]
    need(len(pts)==n,f"Decoded {len(pts)} frames, expected {n}")
    drift=max(abs(x-i/fps) for i,x in enumerate(pts))
    need(drift<.01/fps,"Frame timing discontinuity")
    need(abs(float(v["duration"])-seconds)<=.51/fps+.001,"Picture duration mismatch")
    with (timing/"cues.csv").open(encoding="utf-8-sig") as f:cuts=list(csv.DictReader(f))
    records={}
    if log:
        with log.open(encoding="utf8") as f:records={int(i):name for i,name,cost in csv.reader(f)}
        need(set(records)==set(range(1,n+1)),"Missing render records")
    errors=[]
    last=-1
    for shot in cuts:
        t=float(shot["second"])
        i=round(t*fps)
        need(last<i<n,"Duplicate, unordered or out-of-range cue")
        need(last!=-1 or i==0,"Missing opening cue")
        if log:
            need(records[i+1]==shot["camera"],f"Camera mismatch at frame {i+1}")
            if i:need(records[i]==previous,"Camera switched early")
        previous=shot["camera"]
        errors.append(abs(pts[i]-t))
        last=i
    need(bool(errors) and max(errors)<=.5/fps+.00001,"Cut error exceeds half a frame")
    result=dict(frames=len(pts),picture_s=float(v["duration"]),fps=fps,cues=len(cuts),max_cut_ms=round(max(errors)*1000,3),
                camera_log_checked=bool(log),max_pts_ms=round(1000*drift,4),audio_streams=len(streams))
    need(len(streams)==int(audio is not None),"Unexpected audio track count")
    if audio:
        a=streams[0]
        need(a["codec_name"]=="aac","Expected AAC")
        need(abs(float(a["start_time"])-pts[0])<.5/fps+.001,"Audio start offset")
        need(abs(float(a["duration"])-seconds)<=max(1/fps,.05),"Audio duration mismatch")
        source=probe(audio,"-select_streams","a:0","-show_streams")["streams"][0]
        if source.get("duration"):need(abs(float(source["duration"])-seconds)<max(.1,1/fps),"Source duration mismatch")
        result.update(audio_s=float(a["duration"]),rate=a["sample_rate"],channels=a["channels"])
        if copy:
            src,dst=packets(audio),packets(movie)
            need(len(src)==len(dst)>0,"Audio packet count changed")
            need(all(x[1]==y[1] and abs(x[0]-y[0])<.00005 for x,y in zip(src,dst)),"AAC payload or PTS changed")
            result["verified_packets"]=len(src)
    sp.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(movie.resolve()),"-map","0:v:0","-map","0:a?","-f","null","-"],check=True)
    print(json.dumps(result))
    movie.with_suffix(".qa.json").write_text(json.dumps(result,indent=2))
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie",type=Path)
    p.add_argument("timing",type=Path)
    p.add_argument("--audio",type=Path)
    p.add_argument("--log",type=Path)
    p.add_argument("--copy-aac",action="store_true")
    args=p.parse_args()
    verify(args.movie,args.timing,args.audio,args.log,args.copy_aac)

