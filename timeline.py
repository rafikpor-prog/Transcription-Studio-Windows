"""Stage 7: resumable timeline recognition with padded windows and optional VAD comparison."""
import argparse, json, math, sys, tempfile, os
from pathlib import Path
from transcription import load, write_result, MODELS, CACHE
from multipass import compare
from recovery import recovery
from studio import digest, run
VERSION="0.7.0"

def atomic_json(path, data):
    tmp=path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.flush(); os.fsync(f.fileno())
    tmp.replace(path)

def windows(duration,size,pad):
    for i in range(math.ceil(duration/size)):
        start=i*size; end=min(duration,start+size)
        yield i,start,end,max(0,start-pad),min(duration,end+pad)

def absolute_rows(segments,offset,start,end):
    rows=[]
    for s in segments:
        a,b=s.start+offset,s.end+offset
        if not start <= (a+b)/2 < end: continue
        words=[dict(start=w.start+offset,end=w.end+offset,text=w.word,probability=w.probability) for w in (s.words or []) if w.start is not None and w.end is not None]
        text=s.text.strip()
        if not text: continue
        review=s.avg_logprob < -1 or s.no_speech_prob > .6 or getattr(s,"compression_ratio",0)>2.4
        rows.append(dict(start=max(0,a),end=b,text=text,words=words,review=review,avg_logprob=s.avg_logprob,no_speech_prob=s.no_speech_prob))
    return rows

def recognize_windows(project, engine, audio, name, duration, size, pad, language, vad, identity):
    folder=project/"checkpoints"; folder.mkdir(exist_ok=True)
    rows=[]
    for i,start,end,left,right in windows(duration,size,pad):
        checkpoint=folder/f"{name}-{i:06d}.json"
        key=dict(identity=identity,start=start,end=end,left=left,right=right,vad=vad)
        if checkpoint.exists():
            previous=json.loads(checkpoint.read_text(encoding="utf-8"))
            if previous["key"]!=key: raise ValueError("Checkpoint settings mismatch")
            rows.extend(previous["rows"]); continue
        with tempfile.TemporaryDirectory() as tmp:
            clip=Path(tmp)/"clip.wav"
            run(["ffmpeg","-nostdin","-v","error","-ss",str(left),"-i",str(audio),"-t",str(right-left),"-map","0:a:0","-ac","1","-ar","16000","-c:a","pcm_s16le",str(clip)])
            opts=dict(language=language,beam_size=5,condition_on_previous_text=False,word_timestamps=True,vad_filter=vad)
            if vad: opts["vad_parameters"]=dict(threshold=.35,min_silence_duration_ms=500,speech_pad_ms=500)
            segments,_=engine.transcribe(str(clip),**opts)
            chunk=absolute_rows(segments,left,start,end)
        atomic_json(checkpoint,dict(key=key,rows=chunk))
        rows.extend(chunk); print(f"{name}: {end:.1f}/{duration:.1f}s",flush=True)
    return dict(language=language,segments=rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio",nargs="?");p.add_argument("--resume",type=Path);p.add_argument("--model",choices=MODELS,default="large-v3");p.add_argument("--device",choices=["cpu","cuda"],default="cpu");p.add_argument("--language",default="pl");p.add_argument("--chunk",type=int,default=120);p.add_argument("--pad",type=int,default=3);p.add_argument("--download",action="store_true");p.add_argument("--install-model",action="store_true");p.add_argument("--output",default=str(Path.home()/"TranscriptionStudio"/"Projects"));p.add_argument("--version",action="version",version=VERSION)
    a=p.parse_args()
    if not 30<=a.chunk<=600 or not 0<=a.pad<=10: p.error("chunk 30..600, pad 0..10")
    if a.language=="auto": p.error("Select an explicit language for stable checkpoints, e.g. pl")
    try:
        if a.install_model:
            from faster_whisper.utils import download_model
            print(download_model(a.model,cache_dir=str(CACHE)));return 0
        if a.resume:
            project=a.resume.resolve(strict=True)
        else:
            if not a.audio:
                import tkinter as tk
                from tkinter import filedialog
                r=tk.Tk();r.withdraw();a.audio=filedialog.askopenfilename(title="Wybierz nagranie");r.destroy()
                if not a.audio:return 0
            project=recovery(a.audio,a.output)
        print("Project:",project,flush=True)
        original=next(project.glob("source.*")); raw=project/"working.wav"; dsp=project/"enhanced.wav"; norm=project/"normalized.wav"
        duration=float(run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(raw)]).stdout.strip())
        if not math.isfinite(duration) or duration<=0:raise ValueError("Invalid duration")
        variants={"original":(raw,False),"dsp":(dsp,False),"normalized":(norm,False),"vad":(dsp,True)}
        identity=dict(version=VERSION,model=a.model,language=a.language,device=a.device,chunk=a.chunk,pad=a.pad,source=digest(original),variants={n:digest(v[0]) for n,v in variants.items()})
        manifest=project/"timeline-settings.json"
        if manifest.exists() and json.loads(manifest.read_text(encoding="utf-8"))!=identity:raise ValueError("Resume requires identical settings and files")
        atomic_json(manifest,identity)
        engine=load(a.model,a.device,a.download)
        passes={}
        for name,(audio,vad) in variants.items():
            passes[name]=recognize_windows(project,engine,audio,name,duration,a.chunk,a.pad,a.language,vad,identity)
            atomic_json(project/f"pass-{name}.json",passes[name])
        rows=compare(passes)
        result=dict(version=VERSION,model=a.model,device=a.device,language=a.language,source_sha256=identity["source"],segments=rows,warning="Review all uncertain or alternative-only candidates. VAD can omit quiet speech. Window boundaries may duplicate or omit words.")
        write_result(project,result)
        print(project/"transcript.txt");return 0
    except KeyboardInterrupt:
        print("Interrupted. Resume with --resume PROJECT and same settings.",file=sys.stderr);return 130
    except Exception as e:
        print("Error:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
