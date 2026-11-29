"""Local privacy tools. Redaction is a draft, not guaranteed anonymization."""
import hashlib,json,re,sqlite3,datetime,os,tempfile
from pathlib import Path
VERSION="0.15.0"
def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def verify_source(project,data):
    sources=list(Path(project).glob("source.*"))
    if len(sources)!=1 or not sources[0].is_file() or sources[0].is_symlink():raise ValueError("Expected one regular source file")
    expected=data.get("source_sha256")
    if not expected or sha(sources[0])!=expected:raise ValueError("Source integrity not confirmed")
    return expected
PATTERNS=[
    ("EMAIL",re.compile(r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?!\w)")),
    ("PESEL",re.compile(r"(?<!\d)\d{11}(?!\d)")),
    ("TELEFON",re.compile(r"(?<!\w)(?:\+48[ -]?)?(?:\d{3}[ -]?){2}\d{3}(?!\d)")),
    ("RACHUNEK",re.compile(r"(?<!\w)(?:PL[ -]?)?\d{2}(?:[ -]?\d{4}){6}(?!\d)",re.I)),
]
def redact(data,terms=()):
    # Allowlist only; never carry original words, alternatives, names, or file metadata.
    mapping={};rows=[]
    terms=sorted({t.strip() for t in terms if t.strip()},key=len,reverse=True)
    for r in data["segments"]:
        text=str(r["text"])
        # Structured identifiers first: a name can be part of an email address.
        patterns=dict(PATTERNS)
        for label in ("RACHUNEK","EMAIL","PESEL","TELEFON"):
            text=patterns[label].sub("["+label+"]",text)
        for term in terms:text=re.sub(re.escape(term),"[USUNIĘTO]",text,flags=re.I)
        speaker=str(r.get("speaker","?"))
        if speaker!="?":speaker=mapping.setdefault(speaker,"G"+str(len(mapping)+1))
        rows.append({"start":r["start"],"end":r["end"],"text":text,"speaker":speaker,"review":True})
    return {"segments":rows,"notice":"Kopia z redakcją automatyczną; wymaga kontroli człowieka. Nie gwarantuje anonimowości.","version":VERSION}
def audit(root,event,project_id="",status="ok"):
    # No utterance, full path, prompt, or token stored.
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(root/"audit.sqlite3") as db:
        db.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,utc TEXT,event TEXT,project_id TEXT,status TEXT)")
        db.execute("INSERT INTO events(utc,event,project_id,status) VALUES(?,?,?,?)",(datetime.datetime.now(datetime.timezone.utc).isoformat(),event,project_id,status))
def manifest(project):
    project=Path(project).resolve()
    files={}
    allowed=("report.json","transcript.json","stenogram.json","stenogram-edited.json","timeline-settings.json")
    for p in sorted(project.iterdir()):
        if p.is_file() and not p.is_symlink() and (p.name in allowed or p.name.startswith("source.") or p.suffix.lower() in (".wav",)):
            files[p.name]=sha(p)
    return {"version":VERSION,"files":files,"created":datetime.datetime.now(datetime.timezone.utc).isoformat(),"notice":"Unsigned snapshot; not independent evidence of authenticity."}
def verify_manifest(project,snapshot):
    project=Path(project).resolve();result={}
    for name,value in snapshot["files"].items():
        if Path(name).name!=name or name in (".",".."):raise ValueError("Invalid manifest filename")
        p=project/name
        result[name]=bool(p.is_file() and not p.is_symlink() and sha(p)==value)
    return result
def write_new(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    payload=json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    with path.open("xb") as f:
        try:f.write(payload);f.flush();os.fsync(f.fileno())
        except Exception:
            f.close();path.unlink(missing_ok=True);raise
