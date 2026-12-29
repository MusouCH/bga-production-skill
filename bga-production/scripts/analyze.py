"""Local audio -> editable rhythm evidence. Python 3.10+, numpy/scipy, FFmpeg."""
import argparse,csv,json,hashlib,subprocess as sp
from pathlib import Path
import numpy as np
from scipy import fft,signal,ndimage

def table(file,head,rows):
    with file.open("w",encoding="utf8",newline="") as out:
        writer=csv.writer(out)
        writer.writerow(head.split())
        writer.writerows(rows)

def rhythm(a,t,peaks):
    if len(peaks)<6 or t[-1]<4 or a.std()<1e-6:
        return [],None
    y=a-a.mean()
    ac=signal.correlate(y,y,method="fft")[len(y)-1:]
    ac/=max(float(ac[0]),1e-8)
    lags=signal.find_peaks(ac[:221],distance=3)[0]
    best=sorted([int(i) for i in lags if 48<=i<=218],key=lambda i:-ac[i])[:4]
    cand=[dict(bpm=round(12000/i,3),correlation=round(float(ac[i]),4)) for i in best]
    if not best or ac[best[0]]<.12:return cand,None
    hits=t[peaks]
    weights=a[peaks]
    center=12000/best[0]
    rates=np.arange(center*.988,center*1.012,.01)
    z=np.array([weights@np.exp(2j*np.pi*hits*b/60) for b in rates])
    k=int(abs(z).argmax())
    conf=float(abs(z[k])/weights.sum())
    if conf<.22:return cand,None
    step=float(60/rates[k])
    return cand,dict(bpm=round(float(rates[k]),4),phase_s=float((np.angle(z[k])/(2*np.pi)%1)*step),coherence=round(conf,4))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--fps",type=int,default=30)
    p.add_argument("--spacing",type=float,default=5,help="minimum seconds between suggested edits")
    a=p.parse_args()
    if not a.audio.is_file() or a.fps<1 or a.spacing<.25:p.error("Supply a local file, positive fps and spacing >= .25")
    out=a.out
    if out.exists() and any(out.iterdir()): p.error("Use an empty output folder to protect edits")
    out.mkdir(exist_ok=True,parents=True)
    raw=sp.check_output(["ffmpeg","-nostdin","-v","error","-protocol_whitelist","file,pipe","-i",str(a.audio.resolve()),"-map","0:a:0","-vn","-ar","24000","-ac","1","-f","f32le","-"])
    x=np.frombuffer(raw,"<f4")
    duration=len(x)/24000
    if duration<.1: p.error("Less than 100 ms of audio")
    frames=max(1,round(duration*a.fps))
    windows=np.lib.stride_tricks.sliding_window_view(np.pad(x,(600,600)),1200)[::120]
    blocks=[]
    prev=None
    hann=np.hanning(1200).astype('f')
    for pos in range(0,len(windows),1024):
        w=windows[pos:pos+1024]
        spec=np.abs(fft.rfft(w*hann,axis=1))
        log=np.log1p(spec*1.6)
        flux=np.maximum(0,np.diff(log,axis=0,prepend=log[:1] if prev is None else prev)).mean(1)
        prev=log[-1:].copy()
        blocks.append(np.stack([np.sqrt((w*w).mean(1)),np.linalg.norm(spec[:,2:9],axis=1),
                                np.linalg.norm(spec[:,230:],axis=1),flux],axis=1))
    s=np.concatenate(blocks)
    s[:,3]=ndimage.gaussian_filter1d(s[:,3],1.4)
    s/=np.maximum(np.percentile(s,99,axis=0),1e-7)
    s=np.clip(s,0,3)
    t=np.arange(len(s))*.005
    flux=s[:,3]
    peaks=signal.find_peaks(flux,distance=16,prominence=.15)[0]
    hits=t[peaks]
    candidates,grid=rhythm(flux,t,peaks)
    table(out/"hits.csv","second strength",zip(hits.round(4),flux[peaks].round(4)))
    table(out/"energy.csv","second rms bass air flux",((round(t[i],4),*s[i:i+100].mean(0).round(4)) for i in range(0,len(s),100)))
    beats=[]
    if grid:
        for b in np.arange(grid["phase_s"],duration,60/grid["bpm"]):
            j=np.argmin(abs(hits-b))
            beats.append((round(float(b),5),round(float(hits[j]),5) if abs(b-hits[j])<.05 else ""))
    table(out/"beats.csv","grid_s observed_s",beats)
    ft=np.arange(frames)/a.fps
    pulse=np.zeros(frames)
    for i in peaks:
        k=round(t[i]*a.fps)
        sl=slice(k,k+a.fps)
        pulse[sl]=np.maximum(pulse[sl],flux[i]*np.exp(-np.maximum(0,ft[sl]-t[i])/.09))
    table(out/"pulse.csv","frame1 second transient rms bass air",zip(range(1,frames+1),ft.round(6),pulse.round(4),*[np.interp(ft,t,c).round(4) for c in s.T[:3]]))
    smooth=ndimage.gaussian_filter1d(s[:,0]+.4*s[:,1]+.2*s[:,2],75)
    delta=np.abs(np.gradient(smooth))
    score=delta/max(delta.max(),1e-8)+.45*flux
    times=[0.]
    for j in peaks[np.argsort(-score[peaks])]:
        b=float(t[j])
        if b>duration-a.spacing or min(abs(b-z) for z in times)<a.spacing:continue
        times.append(b)
    table(out/"cues.csv","second camera event",((round(b,5),"Camera","opening" if not b else "review") for b in sorted(times)))
    sha=hashlib.sha256()
    with a.audio.open("rb") as src:
        for block in iter(lambda:src.read(1048576),b""):sha.update(block)
    doc=dict(source_sha256=sha.hexdigest(),seconds=duration,fps=a.fps,frames=frames,attacks=len(peaks),tempo_candidates=candidates,provisional_grid=grid)
    (out/"timing.json").write_text(json.dumps(doc,indent=2))
    print(json.dumps(doc))

if __name__=="__main__":main()
