"""Stage 4: optional local neural denoising and measured loudness normalization."""
import argparse, json, os, re, shutil, sys, tempfile, subprocess, webbrowser
from pathlib import Path
from cleaning import clean, PROFILES
from studio import run, digest
VERSION='0.4.0'

def loudness(path):
    log=run(['ffmpeg','-nostdin','-hide_banner','-i',str(path),'-af','loudnorm=I=-20:TP=-1.5:LRA=11:print_format=json','-f','null','-']).stderr
    return json.loads(re.findall(r'\{[^{}]*"input_i"[^{}]*\}',log,re.S)[-1])

def recovery(source,root,profile='poor-quality',model=None,mix=0.8):
    root=Path(root).resolve(); root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        project=clean(source,tmp,profile,48000)
        report_path=project/'report.json'; report=json.loads(report_path.read_text(encoding='utf-8'))
        raw=project/'working.wav'; dsp=project/'enhanced.wav'; candidate=dsp
        neural={'status':'not requested'}
        if model:
            model=Path(model).resolve(strict=True)
            # Fixed relative filename avoids FFmpeg filter escaping and Windows drive syntax.
            shutil.copyfile(model,project/'neural-model.rnnn')
            args=['ffmpeg','-nostdin','-v','error','-i','working.wav','-af',f'arnndn=m=neural-model.rnnn:mix={mix}','-c:a','pcm_f32le','neural.wav']
            p=subprocess.run(args,cwd=project,capture_output=True,encoding='utf-8',errors='replace',timeout=7200)
            if p.returncode: raise RuntimeError('Neural model failed: '+p.stderr[-1500:])
            candidate=project/'neural.wav'; neural={'status':'completed','model_sha256':digest(project/'neural-model.rnnn'),'mix':mix,'audio_sha256':digest(candidate)}
            (project/'neural-model.rnnn').unlink()
            run(['ffmpeg','-nostdin','-v','error','-i',str(candidate),'-c:a','pcm_s16le',str(project/'neural-preview.wav')])
        measured=loudness(candidate)
        values=[measured[k] for k in ('input_i','input_tp','input_lra','input_thresh','target_offset')]
        if any(not __import__('math').isfinite(float(v)) for v in values):
            shutil.copyfile(candidate,project/'normalized.wav'); status='skipped: silence or nonfinite measurement'
        else:
            filt='loudnorm=I=-20:TP=-1.5:LRA=11:linear=true:print_format=json:'+':'.join(k+'='+v for k,v in zip(('measured_I','measured_TP','measured_LRA','measured_thresh','offset'),values))
            run(['ffmpeg','-nostdin','-v','error','-i',str(candidate),'-af',filt,'-ar','48000','-c:a','pcm_f32le',str(project/'normalized.wav')]); status='completed'
        output=project/'normalized.wav'
        run(['ffmpeg','-nostdin','-v','error','-i',str(output),'-c:a','pcm_s16le',str(project/'normalized-preview.wav')])
        report.update(version=VERSION,recovery={'neural':neural,'normalization':status,'target_lufs':-20,'target_true_peak_dbtp':-1.5,'before':measured,'after':loudness(output),'sha256':digest(output),'warning':'Compare all variants. Neural processing may remove speech; no dereverberation or ASR guarantee.'})
        report_path.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
        page=project/'index.html'; extra='<h2>Regeneracja 0.4.0</h2>'
        if model: extra+='<h3>Neuronowa</h3><audio controls src="neural-preview.wav"></audio>'
        extra+='<h3>Normalizacja LUFS</h3><audio controls src="normalized-preview.wav"></audio><p>Porównaj z oryginałem i DSP. Wyniki w raporcie JSON.</p>'
        page.write_text(page.read_text(encoding='utf-8').replace('0.3.0',VERSION).replace('</html>',extra+'</html>'),encoding='utf-8')
        if digest(next(project.glob('source.*')))!=report['sha256']: raise RuntimeError('Source integrity failure')
        target=root/project.name; project.rename(target)
    return target

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('audio',nargs='?'); p.add_argument('--profile',choices=PROFILES,default='poor-quality'); p.add_argument('--model',type=Path); p.add_argument('--mix',type=float,default=.8); p.add_argument('--output',default=str(Path.home()/'TranscriptionStudio'/'Projects')); p.add_argument('--no-open',action='store_true'); p.add_argument('--version',action='version',version=VERSION); a=p.parse_args()
    if not 0<=a.mix<=1: p.error('--mix must be 0..1')
    try:
        if not a.audio:
            import tkinter as tk
            from tkinter import filedialog
            r=tk.Tk(); r.withdraw(); a.audio=filedialog.askopenfilename(title='Wybierz nagranie'); r.destroy()
            if not a.audio: return 0
        target=recovery(a.audio,a.output,a.profile,a.model,a.mix); print(target)
        if not a.no_open: webbrowser.open((target/'index.html').as_uri())
        return 0
    except Exception as e: print('Blad:',e,file=sys.stderr); return 1
if __name__=='__main__': sys.exit(main())
