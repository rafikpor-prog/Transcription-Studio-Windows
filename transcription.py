"""Offline speech recognition, stage 5."""
import argparse, json, sys, tempfile, os
from pathlib import Path
from studio import digest, analyze
from recovery import recovery
VERSION="0.5.0"
MODELS=("tiny","base","small","medium","large-v3","turbo")
CACHE=Path.home()/"TranscriptionStudio"/"Models"
def load(model, device, download):
    from faster_whisper import WhisperModel
    return WhisperModel(model,device=device,compute_type="float16" if device=="cuda" else "int8",download_root=str(CACHE),local_files_only=not download)
def recognize(engine, audio, language):
    segments, info=engine.transcribe(str(audio),language=None if language=="auto" else language,beam_size=5,condition_on_previous_text=False,vad_filter=False,word_timestamps=True)
    rows=[]
    for s in segments:
        rows.append(dict(start=s.start,end=s.end,text=s.text.strip(),avg_logprob=s.avg_logprob,no_speech_prob=s.no_speech_prob,review=s.avg_logprob < -1 or s.no_speech_prob > .6,words=[dict(start=w.start,end=w.end,text=w.word,probability=w.probability) for w in (s.words or [])]))
        print(f"{s.start:.1f}–{s.end:.1f} s",flush=True)
    return dict(language=info.language,language_probability=info.language_probability,segments=rows)
def write_result(project,result):
    (project/"transcript.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    (project/"transcript.txt").write_text("\n".join(f"[{s['start']:.2f}–{s['end']:.2f}] "+("[DO WERYFIKACJI] " if s["review"] else "")+s["text"] for s in result["segments"]),encoding="utf-8")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio",nargs="?"); p.add_argument("--model",choices=MODELS,default="large-v3"); p.add_argument("--device",choices=["cpu","cuda"],default="cpu"); p.add_argument("--language",default="pl"); p.add_argument("--variant",choices=["original","dsp","normalized"],default="dsp"); p.add_argument("--download",action="store_true"); p.add_argument("--install-model",action="store_true"); p.add_argument("--output",default=str(Path.home()/"TranscriptionStudio"/"Projects")); p.add_argument("--version",action="version",version=VERSION)
    a=p.parse_args()
    try:
        if a.install_model:
            from faster_whisper.utils import download_model
            print(download_model(a.model,cache_dir=str(CACHE))); return 0
        if not a.audio:
            import tkinter as tk
            from tkinter import filedialog
            r=tk.Tk(); r.withdraw(); a.audio=filedialog.askopenfilename(title="Wybierz nagranie"); r.destroy()
            if not a.audio:return 0
        root=Path(a.output).resolve(); root.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            project=analyze(a.audio,tmp) if a.variant=="original" else recovery(a.audio,tmp)
            original=next(project.glob("source.*"))
            audio={"original":original,"dsp":project/"enhanced.wav","normalized":project/"normalized.wav"}[a.variant]
            device=a.device
            try:
                result=recognize(load(a.model,device,a.download),audio,a.language)
            except Exception:
                if device!="cuda":raise
                print("CUDA failed; retry CPU.",file=sys.stderr); device="cpu"
                result=recognize(load(a.model,device,a.download),audio,a.language)
            result.update(version=VERSION,model=a.model,device=device,variant=a.variant,source_sha256=digest(original),audio_sha256=digest(audio),warning="Automatic transcript; review against original. Scores are not calibrated confidence.")
            write_result(project,result)
            target=root/project.name; project.rename(target)
        print(target/"transcript.txt"); return 0
    except Exception as e:
        print("Error:",e,file=sys.stderr); return 1
if __name__=="__main__":sys.exit(main())
