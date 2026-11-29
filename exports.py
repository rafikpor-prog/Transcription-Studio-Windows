"""Stage 12: document exports, preserving source and review flags."""
import json, csv, html, math, os, tempfile, hashlib
from pathlib import Path
from datetime import datetime, timezone

FORMATS=("docx","pdf","xlsx","html","srt","vtt","txt","csv","json")
NOTICE="Transkrypcja automatyczna lub po korekcie użytkownika. Nie stanowi potwierdzenia tożsamości rozmówców. Wymaga porównania z nagraniem."
def stamp(t,sep="."):
    ms=round(float(t)*1000)
    if ms<0:raise ValueError("Negative timestamp")
    h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"
def rows_for(data):
    names=data.get("speaker_names",{})
    rows=[]
    for i,r in enumerate(data["segments"],1):
        a,b=float(r["start"]),float(r["end"])
        if not math.isfinite(a) or not math.isfinite(b) or a<0 or b<a:raise ValueError("Invalid timeline")
        flags=[]
        for k,label in [("review","DO WERYFIKACJI"),("candidate_only","ALTERNATYWNY FRAGMENT"),("overlap","NAKŁADAJĄCE SIĘ GŁOSY"),("word_alignment_stale","ZMIENIONA TREŚĆ LUB GŁOS")]:
            if r.get(k):flags.append(label)
        speaker=r.get("speaker","?");text=str(r["text"])
        if flags:text+=" ["+"; ".join(flags)+"]"
        rows.append((i,a,b,text,str(names.get(speaker,speaker))))
    return rows
def metadata(project,data):
    source=next(iter(Path(project).glob("source.*")),None)
    expected=data.get("source_sha256","")
    actual=""
    if source:
        h=hashlib.sha256()
        with source.open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
        actual=h.hexdigest()
        if expected and actual!=expected:raise ValueError("Source SHA-256 mismatch")
    report=Path(project)/"report.json"
    name=json.loads(report.read_text(encoding="utf-8")).get("original_name",source.name if source else "") if report.exists() else (source.name if source else "")
    return {"Nagranie":name,"SHA-256":actual or expected or "brak","Integralność":"sprawdzona" if actual and expected else "niepotwierdzona względem transkrypcji","Model":str(data.get("model","")),"Eksport UTC":datetime.now(timezone.utc).isoformat(),"Wersja":"po korekcie" if data.get("editor_base_sha256") else "automatyczna"}
def table_rows(rows):
    return [(str(i),stamp(a)+" – "+stamp(b),text,who) for i,a,b,text,who in rows]
def safe_cell(v):
    return "'"+v if v.lstrip().startswith(("=","+","-","@")) else v
def render(path,fmt,data,rows,meta):
    header=("Lp.","Czas","Wypowiedź","Osoba"); table=table_rows(rows)
    if fmt=="docx":
        from docx import Document
        from docx.shared import Cm,Pt,RGBColor
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        d=Document();sec=d.sections[0];sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.left_margin=sec.right_margin=Cm(1.7)
        d.styles["Normal"].font.name="Calibri";d.styles["Normal"].font.size=Pt(10)
        sec.header.paragraphs[0].text="WebMisja Transcription Studio | Stenogram"
        d.add_heading("Stenogram nagrania",0)
        for k,v in meta.items():d.add_paragraph(k+": "+v)
        d.add_paragraph(NOTICE)
        t=d.add_table(rows=1,cols=4);t.style="Table Grid";t.autofit=False
        for col,w in zip(t.columns,[1,4.2,9.5,2.7]):col.width=Cm(w)
        for cells,vals in [(t.rows[0].cells,header)]+[(t.add_row().cells,v) for v in table]:
            for c,v,w in zip(cells,vals,[1,4.2,9.5,2.7]):c.width=Cm(w);c.text=v
        for c in t.rows[0].cells:
            sh=OxmlElement("w:shd");sh.set(qn("w:fill"),"183B50");c._tc.get_or_add_tcPr().append(sh)
            for run in c.paragraphs[0].runs:run.bold=True;run.font.color.rgb=RGBColor(255,255,255)
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        foot=sec.footer.paragraphs[0];foot.add_run("WebMisja.pl | Strona ");field=OxmlElement("w:fldSimple");field.set(qn("w:instr"),"PAGE");foot._p.append(field)
        d.save(path)
    elif fmt=="pdf":
        from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,LongTable,TableStyle
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.lib.pagesizes import A4
        fonts=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
        candidates=[fonts/"arial.ttf",Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
        font=next((x for x in candidates if x.is_file()),None)
        if not font:raise RuntimeError("Missing Unicode font for PDF")
        pdfmetrics.registerFont(TTFont("StudioUnicode",str(font)))
        styles=getSampleStyleSheet()
        for key in ("Normal","Title"):styles[key].fontName="StudioUnicode"
        styles["Normal"].fontSize=9;styles["Normal"].leading=12
        para=lambda x:Paragraph(html.escape(str(x)).replace("\n","<br/>"),styles["Normal"])
        story=[Paragraph("Stenogram nagrania",styles["Title"])]+[para(k+": "+v) for k,v in meta.items()]+[Spacer(1,8),para(NOTICE),Spacer(1,12)]
        t=LongTable([[para(v) for v in header]]+[[para(v) for v in row] for row in table],colWidths=[28,110,290,70],repeatRows=1,splitInRow=1)
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#dce8f0")),("GRID",(0,0),(-1,-1),.35,colors.grey),("VALIGN",(0,0),(-1,-1),"TOP")]))
        story.append(t)
        def footer(c,d):
            c.setFont("StudioUnicode",8);c.drawString(48,30,"WebMisja.pl");c.drawRightString(A4[0]-48,30,str(d.page))
        SimpleDocTemplate(str(path),pagesize=A4,leftMargin=48,rightMargin=48,topMargin=42,bottomMargin=48).build(story,onFirstPage=footer,onLaterPages=footer)
    elif fmt=="xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font,PatternFill,Alignment
        w=Workbook();s=w.active;s.title="Stenogram";s.append(header)
        for row in table:s.append([safe_cell(v) for v in row])
        for c in s[1]:c.font=Font(bold=True,color="FFFFFF");c.fill=PatternFill("solid",fgColor="183B50")
        for row in s.iter_rows(min_row=2):
            for c in row:c.alignment=Alignment(wrap_text=True,vertical="top")
        for k,v in zip("ABCD",[8,35,90,22]):s.column_dimensions[k].width=v
        s.freeze_panes="C2";s.auto_filter.ref=s.dimensions
        m=w.create_sheet("Metadane")
        for k,v in meta.items():m.append([k,safe_cell(v)])
        m.append(["Uwaga",NOTICE]);w.save(path)
    elif fmt=="html":
        esc=lambda s:html.escape(str(s))
        path.write_text('<!doctype html><html lang="pl"><meta charset="utf-8"><title>Stenogram</title><style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:1rem}table{border-collapse:collapse;width:100%}td,th{border:1px solid #999;padding:.5rem;text-align:left;vertical-align:top}th{background:#183b50;color:white}td{white-space:pre-wrap} @media print{thead{display:table-header-group}}</style><h1>Stenogram nagrania</h1>'+''.join('<p>'+esc(k)+': '+esc(v)+'</p>' for k,v in meta.items())+'<p>'+esc(NOTICE)+'</p><table><thead><tr>'+''.join('<th scope="col">'+esc(v)+'</th>' for v in header)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in row)+'</tr>' for row in table)+'</tbody></table></html>',encoding="utf-8")
    elif fmt in ("srt","vtt"):
        sep="," if fmt=="srt" else ".";blocks=[]
        for i,a,b,text,who in rows:
            text=" ".join((who+": "+text).split());text=html.escape(text,quote=False)
            blocks.append(f"{i}\n{stamp(a,sep)} --> {stamp(max(b,a+.001),sep)}\n{text}")
        path.write_text(("WEBVTT\n\n" if fmt=="vtt" else "")+"\n\n".join(blocks)+"\n",encoding="utf-8")
    elif fmt=="csv":
        with path.open("w",encoding="utf-8-sig",newline="") as f:
            w=csv.writer(f,delimiter=";");w.writerow(header);w.writerows([[safe_cell(v) for v in row] for row in table])
    elif fmt=="txt":path.write_text("\n".join([NOTICE]+[k+": "+v for k,v in meta.items()]+[""]+[" | ".join(row) for row in table]),encoding="utf-8")
    elif fmt=="json":path.write_text(json.dumps({"metadata":meta,"notice":NOTICE,"transcript":data},ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    else:raise ValueError("Unsupported format")
def export(project,data,target,fmt):
    project=Path(project).resolve();target=Path(target).resolve()
    if fmt not in FORMATS or target.suffix.lower()!="."+fmt:raise ValueError("Invalid export extension")
    if target.is_relative_to(project) and target.parent!=project/"exports":raise ValueError("Use exports folder or external destination to protect project files")
    if target.exists():raise FileExistsError("Choose a new filename; existing files are protected")
    rows=rows_for(data);meta=metadata(project,data);target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(suffix="."+fmt,dir=target.parent);os.close(fd);tmp=Path(name)
    try:
        render(tmp,fmt,data,rows,meta)
        with target.open("xb") as f:
            try:
                with tmp.open("rb") as src:
                    import shutil
                    shutil.copyfileobj(src,f)
            except Exception:
                f.close();target.unlink(missing_ok=True);raise
    finally:tmp.unlink(missing_ok=True)
    return target
