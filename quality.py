"""Reference-based quality metrics; no audio or transcript text in report."""
import argparse,json,re,time,unicodedata
from pathlib import Path
def normalize(text):
    return " ".join(re.findall(r"\w+",unicodedata.normalize("NFC",text).casefold()))
def distance(a,b):
    # O(min(n,m)) memory.
    if len(a)<len(b):a,b=b,a
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        curr=[i]
        for j,y in enumerate(b,1):curr.append(min(curr[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
        prev=curr
    return prev[-1]
def metrics(reference,hypothesis):
    a,b=normalize(reference),normalize(hypothesis)
    w=a.split();chars=a.replace(" ","")
    return {"reference_words":len(w),"hypothesis_words":len(b.split()),"word_errors":distance(w,b.split()),"wer":distance(w,b.split())/len(w) if w else None,"reference_chars":len(chars),"char_errors":distance(chars,b.replace(" ","")),"cer":distance(chars,b.replace(" ",""))/len(chars) if chars else None}
def main():
    p=argparse.ArgumentParser();p.add_argument("reference",type=Path);p.add_argument("hypothesis",type=Path);p.add_argument("--seconds",type=float);p.add_argument("--audio-seconds",type=float);a=p.parse_args()
    ref=a.reference.read_text(encoding="utf-8-sig");hyp=a.hypothesis.read_text(encoding="utf-8-sig")
    start=time.perf_counter();r=metrics(ref,hyp);r["metric_runtime_seconds"]=time.perf_counter()-start
    if a.seconds is not None and a.audio_seconds is not None:
        if a.seconds<0 or a.audio_seconds<=0:p.error("Invalid durations")
        r["real_time_factor"]=a.seconds/a.audio_seconds
    print(json.dumps(r,indent=2));return 0
if __name__=="__main__":raise SystemExit(main())
