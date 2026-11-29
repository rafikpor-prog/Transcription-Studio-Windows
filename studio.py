"""WebMisja Transcription Studio 0.1.0 — local diagnostic console."""
import argparse, hashlib, json, re, shutil, subprocess, sys, tempfile, uuid
from pathlib import Path

VERSION = "0.1.0"

def run(args):
    p = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace", timeout=7200)
    if p.returncode:
        raise RuntimeError(p.stderr[-2000:] or "Media processing failed")
    return p

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()

def analyze(source, root):
    source = Path(source).resolve(strict=True)
    if not source.is_file():
        raise ValueError("Select a regular file")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError("Missing "+tool+"; run Install.cmd")
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    project = root / uuid.uuid4().hex
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        work = Path(tmp)
        copy = work / ("source"+source.suffix)
        sha = digest(source)
        shutil.copyfile(source, copy)
        if digest(copy) != sha or digest(source) != sha:
            raise RuntimeError("Source changed during import")
        meta = json.loads(run(["ffprobe","-v","error","-select_streams","a:0","-show_streams","-show_format","-of","json",str(copy)]).stdout)
        if not meta.get("streams"):
            raise ValueError("No audio stream")
        log = run(["ffmpeg","-nostdin","-hide_banner","-i",str(copy),"-map","0:a:0","-vn","-af","volumedetect,silencedetect=n=-40dB:d=0.5","-f","null","-"]).stderr
        levels = {}
        for key in ("mean_volume","max_volume"):
            m = re.search(key+r":\s*(-?\d+(?:\.\d+)?) dB", log)
            levels[key+"_dbfs"] = float(m.group(1)) if m else None
        silence = []
        start = None
        for line in log.splitlines():
            m = re.search(r"silence_start:\s*(-?[\d.]+)",line)
            if m: start = float(m.group(1))
            m = re.search(r"silence_end:\s*(-?[\d.]+)",line)
            if m and start is not None:
                silence.append({"start":start,"end":float(m.group(1))})
                start = None
        report = {"version":VERSION,"sha256":sha,"original_name":source.name,
                  "metadata":meta,"levels":levels,"quiet_intervals":silence,
                  "possible_peak_saturation":levels["max_volume_dbfs"] is not None and levels["max_volume_dbfs"] >= -0.1,
                  "note":"Quiet threshold -40 dB / 0.5 s; not speech detection. Peak warning is not proof of clipping."}
        (work/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        # Commit completed files only; never overwrite an existing project.
        project.mkdir()
        try:
            for item in work.iterdir(): item.rename(project/item.name)
        except Exception:
            shutil.rmtree(project)
            raise
    return project

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio", nargs="?")
    p.add_argument("--output",default=str(Path.home()/"TranscriptionStudio"/"Projects"))
    p.add_argument("--version",action="version",version=VERSION)
    args = p.parse_args()
    try:
        if not args.audio:
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            root.withdraw()
            args.audio = filedialog.askopenfilename(title="Wybierz nagranie / Select audio")
            root.destroy()
            if not args.audio: return 0
        print("Analiza lokalna / Local analysis...",flush=True)
        print("Raport / Report:",analyze(args.audio,args.output)/"report.json")
        return 0
    except Exception as e:
        print("Blad / Error:",e,file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
