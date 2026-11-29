"""Stage 2: local WAV derivatives and audio visualizations."""
import argparse, html, json, shutil, sys, tempfile, webbrowser
from pathlib import Path
from studio import analyze, run, digest

VERSION = "0.2.0"

def process(source, root, rate=48000):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        project = analyze(source, tmp)
        report = json.loads((project/"report.json").read_text(encoding="utf-8"))
        original = next(project.glob("source.*"))
        wav = project/"working.wav"
        run(["ffmpeg","-nostdin","-v","error","-i",str(original),"-map","0:a:0","-vn","-ar",str(rate),"-c:a","pcm_f32le","-rf64","auto",str(wav)])
        for name, filt in [
            ("waveform","showwavespic=s=1400x260:split_channels=1"),
            ("spectrogram","showspectrumpic=s=1400x600:legend=1:scale=log:fscale=log"),
            ("spectrum","showfreqs=s=1400x400:mode=line:fscale=log:ascale=log")]:
            run(["ffmpeg","-nostdin","-v","error","-i",str(wav),"-filter_complex","[0:a:0]"+filt+"[v]","-map","[v]","-frames:v","1","-threads","1",str(project/(name+".png"))])
        report.update(version=VERSION, working_rate=rate, working_sha256=digest(wav),
                      working_codec="pcm_f32le", spectrum_note="Spectrum is first rendered FFT frame; spectrogram covers recording.")
        if digest(original)!=report["sha256"]:
            raise RuntimeError("Source copy integrity failure")
        (project/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        # Browser playback uses a separate compatible PCM16 copy, never the source.
        run(["ffmpeg","-nostdin","-v","error","-i",str(wav),"-c:a","pcm_s16le",str(project/"preview.wav")])
        title=html.escape(report["original_name"])
        (project/"index.html").write_text(
            '<!doctype html><html lang="pl"><meta charset="utf-8"><title>Studio audio</title>'
            '<style>body{font:18px system-ui;max-width:1450px;margin:2rem auto;padding:1rem;background:#111827;color:#eee}img,audio{width:100%}a{color:#93c5fd}</style>'
            '<h1>WebMisja Transcription Studio 0.2.0</h1><p>'+title+'</p>'
            '<audio controls preload="metadata" src="preview.wav"></audio>'
            '<p><a href="report.json">Raport JSON</a></p><h2>Fala dźwiękowa</h2><img src="waveform.png" alt="Fala dźwiękowa">'
            '<h2>Spektrogram całego nagrania</h2><img src="spectrogram.png" alt="Spektrogram">'
            '<h2>Widmo początkowej ramki FFT</h2><img src="spectrum.png" alt="Widmo częstotliwości"></html>',encoding="utf-8")
        target=root/project.name
        if target.exists(): raise FileExistsError(target)
        project.rename(target)
    return target

def main():
    p=argparse.ArgumentParser()
    p.add_argument("audio",nargs="?")
    p.add_argument("--output",default=str(Path.home()/"TranscriptionStudio"/"Projects"))
    p.add_argument("--rate",type=int,choices=[16000,24000,44100,48000],default=48000)
    p.add_argument("--no-open",action="store_true")
    p.add_argument("--version",action="version",version=VERSION)
    a=p.parse_args()
    try:
        if not a.audio:
            import tkinter as tk
            from tkinter import filedialog
            r=tk.Tk(); r.withdraw()
            a.audio=filedialog.askopenfilename(title="Wybierz nagranie")
            r.destroy()
            if not a.audio: return 0
        print("Analiza lokalna...",flush=True)
        project=process(a.audio,a.output,a.rate)
        print(project)
        if not a.no_open: webbrowser.open((project/"index.html").as_uri())
        return 0
    except Exception as e:
        print("Blad:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
