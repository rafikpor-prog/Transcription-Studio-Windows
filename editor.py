"""Non-destructive transcript editing and synchronized playback."""
import json, hashlib, copy, tempfile, os, uuid
from datetime import datetime, timezone
from pathlib import Path
from diarization import stamp

def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load_document(project):
    project=Path(project)
    base=project/"stenogram.json"
    if not base.exists():base=project/"transcript.json"
    key=fingerprint(base)
    data=json.loads(base.read_text(encoding="utf-8"))
    edit=project/"stenogram-edited.json"
    if edit.exists():
        saved=json.loads(edit.read_text(encoding="utf-8"))
        if saved.get("editor_base_sha256")!=key:raise ValueError("Zmieniła się transkrypcja źródłowa. Zachowaj korekty przed ponownym importem.")
        data=saved
    data["editor_base_sha256"]=key
    return base,data

def save_document(project,base,data):
    if fingerprint(base)!=data["editor_base_sha256"]:raise ValueError("Źródło zostało zmienione")
    target=Path(project)/"stenogram-edited.json"
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=project,delete=False) as f:
        temp=Path(f.name)
        try:
            json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False);f.flush();os.fsync(f.fileno())
        except Exception:
            f.close();temp.unlink(missing_ok=True);raise
    try:
        if target.exists() and target.read_bytes()!=temp.read_bytes():
            history=Path(project)/"revisions";history.mkdir(exist_ok=True)
            revision=history/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+"-"+uuid.uuid4().hex[:8]+".json")
            with revision.open("xb") as f:f.write(target.read_bytes())
        os.replace(temp,target)
    finally:temp.unlink(missing_ok=True)

def correct(row,text,speaker,review):
    if text!=row["text"]:
        row.setdefault("automatic_text",row["text"])
        row["text"]=text
        row["word_alignment_stale"]=True
    if speaker!=row.get("speaker","?"):
        row.setdefault("automatic_speaker",row.get("speaker","?"))
        row["speaker"]=speaker
        row["word_alignment_stale"]=True
    row["review"]=bool(review)

def create_editor(parent):
    from PySide6.QtCore import Qt,QUrl,QTimer
    from PySide6.QtGui import QShortcut,QKeySequence
    from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput
    from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QPushButton,QComboBox,QLineEdit,QCheckBox,QTableWidget,QTableWidgetItem,QHeaderView,QSlider,QLabel,QMessageBox,QFileDialog,QInputDialog
    class Editor(QWidget):
        def __init__(self):
            super().__init__(parent);self.data=None;self.project=None;self.base=None;self.dirty=False;self.loading=False;self.active=-1;self.pending=None
            layout=QVBoxLayout(self)
            self.player=QMediaPlayer(self);self.audio=QAudioOutput(self);self.player.setAudioOutput(self.audio);self.audio.setVolume(.8)
            self.variant=QComboBox();self.variant.setAccessibleName("Ścieżka audio");self.variant.currentIndexChanged.connect(self.switch)
            self.speed=QComboBox();self.speed.addItems(["0.5","0.75","1.0","1.25","1.5","2.0"]);self.speed.setCurrentText("1.0");self.speed.currentTextChanged.connect(lambda s:self.player.setPlaybackRate(float(s)))
            self.loop=QCheckBox("Pętla zaznaczenia")
            controls=QHBoxLayout();layout.addLayout(controls)
            for name,fn in [("Odtwórz / Pauza",self.toggle),("-5 s",lambda:self.seek(self.player.position()-5000)),("+5 s",lambda:self.seek(self.player.position()+5000))]:
                b=QPushButton(name);b.clicked.connect(fn);controls.addWidget(b)
            controls.addWidget(self.variant);controls.addWidget(self.speed);controls.addWidget(self.loop)
            self.slider=QSlider(Qt.Horizontal);self.slider.setAccessibleName("Pozycja nagrania");self.slider.sliderMoved.connect(self.seek);layout.addWidget(self.slider)
            self.clock=QLabel("00:00:00");layout.addWidget(self.clock)
            self.player.durationChanged.connect(lambda d:self.slider.setRange(0,d));self.player.positionChanged.connect(self.position)
            self.player.mediaStatusChanged.connect(self.ready);self.player.errorOccurred.connect(lambda e,s:self.clock.setText("Błąd audio: "+s))
            filters=QHBoxLayout();layout.addLayout(filters);self.search=QLineEdit();self.search.setPlaceholderText("Szukaj wypowiedzi lub głosu");self.search.setAccessibleName("Szukaj");self.only=QCheckBox("Tylko do weryfikacji");filters.addWidget(self.search);filters.addWidget(self.only)
            self.search.textChanged.connect(self.filter);self.only.toggled.connect(self.filter)
            self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(["Czas","Wypowiedź","Osoba","Weryfikacja"]);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);layout.addWidget(self.table)
            self.table.itemChanged.connect(self.changed);self.table.cellDoubleClicked.connect(lambda r,c:self.jump(r) if c==0 else None)
            bar=QHBoxLayout();layout.addLayout(bar)
            for label,fn in [("Przejdź do wypowiedzi",lambda:self.jump(self.table.currentRow())),("Zapisz korekty",self.save),("Eksport dokumentu",self.export_document)]:
                b=QPushButton(label);b.clicked.connect(fn);bar.addWidget(b)
            self.status=QLabel("Wczytaj projekt");layout.addWidget(self.status)
            self.autosave=QTimer(self);self.autosave.setInterval(30000);self.autosave.timeout.connect(self.auto_save);self.autosave.start()
            QShortcut(QKeySequence("Ctrl+S"),self).activated.connect(self.save)
            QShortcut(QKeySequence("Ctrl+Space"),self).activated.connect(self.toggle)
        def confirm(self):
            if not self.dirty:return True
            return QMessageBox.question(self,"Korekty","Odrzucić niezapisane korekty?")==QMessageBox.Yes
        def open(self,project):
            if not self.confirm():return False
            base,data=load_document(project)
            self.player.stop();self.project=Path(project);self.base=base;self.data=data;self.dirty=False;self.loading=True;self.active=-1
            self.table.setRowCount(len(data["segments"]))
            for i,r in enumerate(data["segments"]):
                for j,v in enumerate([stamp(r["start"])+" – "+stamp(r["end"]),r["text"],r.get("speaker","?"),""]):
                    item=QTableWidgetItem(str(v))
                    if j in (0,3):item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    if j==3:item.setFlags(item.flags()|Qt.ItemIsUserCheckable);item.setCheckState(Qt.Checked if r.get("review") else Qt.Unchecked)
                    self.table.setItem(i,j,item)
            self.variant.clear()
            for label,name in [("Oryginał – kopia PCM","preview.wav"),("DSP","enhanced-preview.wav"),("Normalizacja","normalized-preview.wav")]:
                p=self.project/name
                if p.is_file():self.variant.addItem(label,str(p))
            if not self.variant.count():
                for p in self.project.glob("source.*"):self.variant.addItem("Oryginał",str(p));break
            self.loading=False;self.switch();self.filter();self.status.setText("Źródło zachowane; korekty zapisywane oddzielnie");return True
        def switch(self):
            if self.loading:return
            path=self.variant.currentData()
            if path:
                self.pending=self.player.position();self.player.stop();self.player.setSource(QUrl.fromLocalFile(path))
        def ready(self,status):
            if status==QMediaPlayer.LoadedMedia and self.pending is not None:
                self.seek(self.pending);self.pending=None
        def seek(self,ms):self.player.setPosition(max(0,min(ms,self.player.duration())))
        def toggle(self):
            if self.player.playbackState()==QMediaPlayer.PlayingState:self.player.pause()
            else:self.player.play()
        def jump(self,row):
            if self.data and 0<=row<len(self.data["segments"]):self.seek(round(self.data["segments"][row]["start"]*1000))
        def position(self,ms):
            if not self.slider.isSliderDown():self.slider.setValue(ms)
            self.clock.setText(stamp(ms/1000))
            if not self.data:return
            rows=self.data["segments"];r=self.table.currentRow()
            if self.loop.isChecked() and 0<=r<len(rows) and ms>=rows[r]["end"]*1000:
                self.jump(r);return
            active=next((i for i,row in enumerate(rows) if row["start"]*1000<=ms<row["end"]*1000),-1)
            if active!=self.active:
                self.active=active
                if active>=0 and not self.table.isRowHidden(active) and not self.loop.isChecked() and self.table.state()!=QTableWidget.EditingState:
                    self.table.selectRow(active);self.table.scrollToItem(self.table.item(active,0))
        def changed(self,item):
            if self.loading or not self.data:return
            i=item.row();correct(self.data["segments"][i],self.table.item(i,1).text(),self.table.item(i,2).text().strip() or "?",self.table.item(i,3).checkState()==Qt.Checked);self.dirty=True;self.status.setText("Niezapisane korekty")
        def filter(self):
            if not self.data:return
            q=self.search.text().casefold()
            for i,r in enumerate(self.data["segments"]):self.table.setRowHidden(i,(self.only.isChecked() and not r.get("review")) or q not in (r["text"]+" "+r.get("speaker","?")).casefold())
        def export_document(self):
            if not self.data:return
            from exports import FORMATS,export
            fmt,ok=QInputDialog.getItem(self,"Eksport","Format",list(FORMATS),0,False)
            if not ok:return
            folder=self.project/"exports";folder.mkdir(exist_ok=True)
            target,_=QFileDialog.getSaveFileName(self,"Eksport",str(folder/("stenogram."+fmt)),fmt.upper()+" (*."+fmt+")")
            if not target:return
            try:
                export(self.project,self.data,target,fmt)
                from privacy import audit
                audit(Path.home()/"TranscriptionStudio","export_"+fmt,self.project.name);self.status.setText("Wyeksportowano: "+target)
            except Exception as e:QMessageBox.warning(self,"Eksport",str(e))
        def auto_save(self):
            if self.dirty and self.data:
                try:save_document(self.project,self.base,self.data);self.dirty=False;self.status.setText("Autozapis wykonany")
                except Exception as e:self.status.setText("Błąd autozapisu: "+str(e))
        def save(self):
            if not self.data:return
            try:save_document(self.project,self.base,self.data);self.dirty=False;self.status.setText("Zapisano stenogram-edited.json")
            except Exception as e:QMessageBox.warning(self,"Zapis",str(e))
    return Editor()
