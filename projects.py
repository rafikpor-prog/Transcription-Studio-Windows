"""Local project index and durable queue metadata."""
import sqlite3,json
from pathlib import Path
from datetime import datetime,timezone
def now():return datetime.now(timezone.utc).isoformat()
class Library:
    def __init__(self,path):
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path)
        self.db.executescript("""CREATE TABLE IF NOT EXISTS projects(path TEXT PRIMARY KEY,name TEXT,status TEXT,updated TEXT);
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY,mode TEXT,args TEXT,status TEXT,updated TEXT);""")
        self.db.execute("UPDATE jobs SET status='interrupted' WHERE status='running'");self.db.commit()
    def scan(self,root):
        for p in Path(root).glob("*/report.json"):
            try:
                data=json.loads(p.read_text(encoding="utf-8"));folder=p.parent.resolve()
                status="edited" if (folder/"stenogram-edited.json").exists() else "transcribed" if (folder/"transcript.json").exists() else "prepared"
                self.db.execute("INSERT INTO projects VALUES(?,?,?,?) ON CONFLICT(path) DO UPDATE SET name=excluded.name,status=excluded.status,updated=excluded.updated",(str(folder),data.get("original_name",folder.name),status,datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat()))
            except (OSError,ValueError):continue
        self.db.commit()
    def list(self):
        return [r for r in self.db.execute("SELECT path,name,status,updated FROM projects ORDER BY updated DESC") if Path(r[0]).is_dir()]
    def enqueue(self,mode,args):
        cur=self.db.execute("INSERT INTO jobs(mode,args,status,updated) VALUES(?,?,?,?)",(mode,json.dumps(args,ensure_ascii=False),"queued",now()));self.db.commit();return cur.lastrowid
    def next(self):
        row=self.db.execute("SELECT id,mode,args FROM jobs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
        return (row[0],row[1],json.loads(row[2])) if row else None
    def status(self,id,status):
        self.db.execute("UPDATE jobs SET status=?,updated=? WHERE id=?",(status,now(),id));self.db.commit()
    def jobs(self):return list(self.db.execute("SELECT id,mode,status,updated FROM jobs ORDER BY id DESC"))
    def close(self):self.db.close()
