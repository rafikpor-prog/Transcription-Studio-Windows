"""Stage 8: local diarization and conservative speaker assignment."""
import argparse, csv, json, math, os, sys, tempfile
from pathlib import Path
from timeline import atomic_json
from studio import digest, run
VERSION="0.8.0"

def label_turns(turns):
    labels={}; result=[]
    for start,end,raw in sorted(turns,key=lambda t:(t[0],t[1],str(t[2]))):
        if not math.isfinite(start) or not math.isfinite(end) or end<=start: continue
        label=labels.setdefault(raw,f"G{len(labels)+1}")
        result.append(dict(start=start,end=end,speaker=label))
    return result

def assign(start,end,turns):
    # Union intersections per speaker to avoid counting repeated tracks twice.
    spans={}
    for t in turns:
        a=max(start,t["start"]); b=min(end,t["end"])
        if b>a: spans.setdefault(t["speaker"],[]).append((a,b))
    scores={}
    for label,parts in spans.items():
        total=0; a,b=sorted(parts)[0]
        for x,y in sorted(parts)[1:]:
            if x>b: total+=b-a; a,b=x,y
            else: b=max(b,y)
        scores[label]=total+b-a
    overlap=any(max(a,c)<min(b,d) for g,parts in spans.items() for h,other in spans.items() if g<h for a,b in parts for c,d in other)
    ranked=sorted(scores,key=lambda g:(-scores[g],g))
    if not ranked or end<=start: return "?",True,overlap,ranked
    best=ranked[0]; coverage=scores[best]/(end-start)
    ambiguous=len(ranked)>1 and scores[ranked[1]]>=.8*scores[best]
    return ("?" if ambiguous or coverage<.5 else best),bool(ambiguous or coverage<.5 or overlap),overlap,ranked

def attribute(segments,turns):
    result=[]
    for index,s in enumerate(segments):
        row=dict(s)
        speaker,review,overlap,candidates=assign(s["start"],s["end"],turns)
        words=[]
        for w in s.get("words",[]):
            g,r,o,c=assign(w["start"],w["end"],turns)
            words.append(dict(w,speaker=g,speaker_review=r,overlap=o))
        # Do not silently split text or discard punctuation when word alignment is incomplete.
        groups={w["speaker"] for w in words if w["speaker"]!="?"}
        if len(groups)>1: speaker="?"; review=True
        row.update(row_id=index+1,speaker=speaker,speaker_review=review,overlap=overlap,speaker_candidates=candidates,words=words,review=bool(s.get("review") or review or s.get("candidate_only")))
        result.append(row)
    return result

def stamp(seconds):
    ms=round(max(0,seconds)*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"

def export(project,data,names):
    rows=data["segments"]
    # Preserve the input transcript.json unchanged.
    atomic_json(project/"stenogram.json",dict(data,speaker_names=names))
    with (project/"stenogram.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f,delimiter=";");writer.writerow(["Czas","Wypowiedź","Osoba","Weryfikacja"])
        for r in rows:
            text=r["text"]
            name=names.get(r["speaker"],r["speaker"])
            # Protect spreadsheet consumers against formula injection.
            safe=lambda x: "'"+x if x.lstrip().startswith(("=","+","-","@")) else x
            writer.writerow([stamp(r["start"])+" – "+stamp(r["end"]),safe(text),safe(name),"TAK" if r["review"] else ""])
    (project/"stenogram.txt").write_text("\n".join(f"{stamp(r['start'])} – {stamp(r['end'])} | {names.get(r['speaker'],r['speaker'])} | "+("[DO WERYFIKACJI] " if r["review"] else "")+r["text"] for r in rows),encoding="utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path);p.add_argument("--model-dir",type=Path);p.add_argument("--turns",type=Path,help="Local JSON array of start/end/speaker intervals");p.add_argument("--names",type=Path);p.add_argument("--speakers",type=int);p.add_argument("--min-speakers",type=int);p.add_argument("--max-speakers",type=int);p.add_argument("--device",choices=["cpu","cuda"],default="cpu");p.add_argument("--version",action="version",version=VERSION)
    a=p.parse_args()
    try:
        project=a.project.resolve(strict=True); source=next(project.glob("source.*"))
        data=json.loads((project/"transcript.json").read_text(encoding="utf-8"))
        if data.get("source_sha256")!=digest(source):raise ValueError("Transcript/source SHA-256 mismatch")
        if a.turns:
            raw=json.loads(a.turns.read_text(encoding="utf-8"))
            turns=label_turns([(float(t["start"]),float(t["end"]),str(t["speaker"])) for t in raw])
        else:
            if not a.model_dir:raise ValueError("Provide --model-dir or --turns")
            os.environ["HF_HUB_OFFLINE"]="1";os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
            import torch
            from pyannote.audio import Pipeline
            pipeline=Pipeline.from_pretrained(str(a.model_dir.resolve(strict=True)))
            pipeline.to(torch.device(a.device))
            opts={k:v for k,v in dict(num_speakers=a.speakers,min_speakers=a.min_speakers,max_speakers=a.max_speakers).items() if v is not None}
            with tempfile.TemporaryDirectory() as tmp:
                wav=Path(tmp)/"diarization.wav"
                run(["ffmpeg","-nostdin","-v","error","-i",str(source),"-map","0:a:0","-ac","1","-ar","16000","-c:a","pcm_s16le",str(wav)])
                output=pipeline(str(wav),**opts)
            annotation=getattr(output,"speaker_diarization",output)
            turns=label_turns([(t.start,t.end,g) for t,_,g in annotation.itertracks(yield_label=True)])
        names=json.loads(a.names.read_text(encoding="utf-8")) if a.names else {}
        if not isinstance(names,dict) or any(not isinstance(v,str) or "\n" in v or "\r" in v for v in names.values()):raise ValueError("Invalid speaker names")
        result=dict(data,diarization_version=VERSION,segments=attribute(data["segments"],turns),speaker_turns=turns,speaker_count=len({t["speaker"] for t in turns}),diarization_warning="Estimated speaker clusters, not identities. ? means ambiguous or insufficient coverage. Overlap and quiet speech require listening.")
        export(project,result,names);print(project/"stenogram.csv");return 0
    except Exception as e:
        print("Error:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
