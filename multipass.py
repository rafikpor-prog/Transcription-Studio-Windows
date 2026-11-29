"""Multi-pass transcription with conservative temporal comparison."""
import argparse, json, re, sys, tempfile
from pathlib import Path
from difflib import SequenceMatcher
from transcription import load, recognize, write_result, MODELS, CACHE
from recovery import recovery
from studio import digest
VERSION="0.6.0"
def tokens(text):
    return re.findall(r"\w+",text.casefold())
def compare(passes):
    base=passes["original"]["segments"]
    rows=[]
    for s in base:
        row=dict(s)
        alternatives={}
        for name,result in passes.items():
            if name=="original":continue
            matches=[t for t in result["segments"] if min(s["end"],t["end"])-max(s["start"],t["start"])>0]
            text=" ".join(t["text"] for t in matches)
            score=SequenceMatcher(None,tokens(s["text"]),tokens(text),autojunk=False).ratio()
            alternatives[name]={"text":text,"similarity":score}
        row["alternatives"]=alternatives
        row["review"]=bool(s["review"] or any(a["similarity"]<.8 for a in alternatives.values()))
        row["source_variant"]="original"
        rows.append(row)
    # Preserve potential speech missed in the original; never silently insert it as verified.
    for name,result in passes.items():
        if name=="original":continue
        for s in result["segments"]:
            if not any(min(s["end"],t["end"])-max(s["start"],t["start"])>0 for t in base):
                rows.append(dict(s,review=True,source_variant=name,alternatives={},candidate_only=True))
    return sorted(rows,key=lambda s:(s["start"],s["end"]))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio",nargs="?");p.add_argument("--model",choices=MODELS,default="large-v3");p.add_argument("--device",choices=["cpu","cuda"],default="cpu");p.add_argument("--language",default="pl");p.add_argument("--download",action="store_true");p.add_argument("--install-model",action="store_true");p.add_argument("--output",default=str(Path.home()/"TranscriptionStudio"/"Projects"));p.add_argument("--version",action="version",version=VERSION)
    a=p.parse_args()
    try:
        if a.install_model:
            from faster_whisper.utils import download_model
            print(download_model(a.model,cache_dir=str(CACHE)));return 0
        if not a.audio:
            import tkinter as tk
            from tkinter import filedialog
            r=tk.Tk();r.withdraw();a.audio=filedialog.askopenfilename(title="Wybierz nagranie");r.destroy()
            if not a.audio:return 0
        root=Path(a.output).resolve();root.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            project=recovery(a.audio,tmp)
            original=next(project.glob("source.*"))
            variants={"original":original,"dsp":project/"enhanced.wav","normalized":project/"normalized.wav"}
            device=a.device
            def all_passes(device):
                engine=load(a.model,device,a.download)
                results={}
                for name,path in variants.items():
                    print("Pass:",name,flush=True)
                    lang=a.language if not results else results["original"]["language"]
                    results[name]=recognize(engine,path,lang)
                return results
            try: passes=all_passes(device)
            except Exception:
                if device!="cuda":raise
                print("CUDA failed; retry all passes on CPU",file=sys.stderr);device="cpu";passes=all_passes(device)
            for name,result in passes.items():
                (project/("pass-"+name+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
            result=dict(version=VERSION,model=a.model,device=device,language=passes["original"]["language"],segments=compare(passes),source_sha256=digest(original),variants={n:digest(p) for n,p in variants.items()},warning="Original retained as baseline. Alternative candidates may duplicate or hallucinate speech; review against audio. Similarity is not confidence.")
            write_result(project,result)
            target=root/project.name;project.rename(target)
        print(target/"transcript.txt");return 0
    except Exception as e:
        print("Error:",e,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
