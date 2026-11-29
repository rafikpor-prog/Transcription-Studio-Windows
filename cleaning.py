"""Stage 3: local DSP, retaining the original and stage 2 derivatives."""
import argparse, json, re, sys, tempfile, webbrowser
from pathlib import Path
from audio_engine import process
from studio import run, digest
VERSION = '0.3.0'
PROFILES = {'standard':(55,5,1.5,1.5),'meeting':(75,8,2,2),'phone':(90,8,2,2),'poor-quality':(75,12,2.5,3),'extreme':(100,18,3,4),'forensic':(45,3,1.3,1)}

def levels(path):
    log=run(['ffmpeg','-nostdin','-hide_banner','-i',str(path),'-af','volumedetect','-f','null','-']).stderr
    result={}
    for key in ('mean_volume','max_volume'):
        m=re.search(key+r':\s*(-?\d+(?:\.\d+)?) dB',log)
        result[key+'_dbfs']=float(m.group(1)) if m else None
    return result

def clean(source,root,profile='poor-quality',rate=48000):
    hp,nr,ratio,makeup=PROFILES[profile]
    root=Path(root).resolve(); root.mkdir(parents=True,exist_ok=True)
    filters=f'highpass=f={hp},afftdn=nr={nr}:nf=-50:tn=1,acompressor=threshold=0.063:ratio={ratio}:attack=15:release=250:makeup={makeup},alimiter=limit=0.891:level=0:latency=1'
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        project=process(source,tmp,rate)
        rp=project/'report.json'; report=json.loads(rp.read_text(encoding='utf-8'))
        wav=project/'working.wav'; enhanced=project/'enhanced.wav'
        before=levels(wav)
        run(['ffmpeg','-nostdin','-v','error','-i',str(wav),'-af',filters,'-c:a','pcm_f32le','-rf64','auto',str(enhanced)])
        after=levels(enhanced)
        run(['ffmpeg','-nostdin','-v','error','-i',str(enhanced),'-c:a','pcm_s16le',str(project/'enhanced-preview.wav')])
        run(['ffmpeg','-nostdin','-v','error','-i',str(enhanced),'-filter_complex','showwavespic=s=1400x260:split_channels=1','-frames:v','1','-threads','1',str(project/'enhanced-waveform.png')])
        report.update(version=VERSION,cleaning={'profile':profile,'filters':filters,'before':before,'after':after,'sha256':digest(enhanced),'warning':'DSP may remove speech; compare with source. Peak limiting is not declipping.'})
        rp.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
        page=project/'index.html'
        extra=f'''<h2>Oczyszczanie: {profile}</h2><p>A: kopia źródła powyżej. B: wersja filtrowana poniżej. Filtry mogą zniekształcać mowę.</p><audio controls preload="metadata" src="enhanced-preview.wav"></audio><h2>Fala po filtracji</h2><img src="enhanced-waveform.png" alt="Fala po filtracji"><p>Średni poziom: {before['mean_volume_dbfs']} → {after['mean_volume_dbfs']} dBFS</p>'''
        page.write_text(page.read_text(encoding='utf-8').replace('0.2.0','0.3.0').replace('</html>',extra+'</html>'),encoding='utf-8')
        if digest(next(project.glob('source.*')))!=report['sha256']: raise RuntimeError('Source integrity failure')
        target=root/project.name; project.rename(target)
    return target

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('audio',nargs='?'); p.add_argument('--profile',choices=PROFILES,default='poor-quality')
    p.add_argument('--rate',type=int,choices=[16000,24000,44100,48000],default=48000)
    p.add_argument('--output',default=str(Path.home()/'TranscriptionStudio'/'Projects'))
    p.add_argument('--no-open',action='store_true'); p.add_argument('--version',action='version',version=VERSION)
    a=p.parse_args()
    try:
        if not a.audio:
            import tkinter as tk
            from tkinter import filedialog
            r=tk.Tk(); r.withdraw(); a.audio=filedialog.askopenfilename(title='Wybierz nagranie'); r.destroy()
            if not a.audio: return 0
        print('Oczyszczanie lokalne:',a.profile,flush=True)
        target=clean(a.audio,a.output,a.profile,a.rate); print(target)
        if not a.no_open: webbrowser.open((target/'index.html').as_uri())
        return 0
    except Exception as e:
        print('Blad:',e,file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
