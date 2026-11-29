"""WebMisja Transcription Studio desktop shell."""
import sys, json, os, shutil
from pathlib import Path
VERSION="1.0.0-rc1"

if getattr(sys,"frozen",False):
    os.environ["PATH"]=str(Path(sys.executable).parent)+os.pathsep+os.environ.get("PATH","")

def dispatch():
    if len(sys.argv)>1 and sys.argv[1]=="--self-test":
        import subprocess, tempfile
        from PySide6.QtWidgets import QApplication
        from PySide6.QtMultimedia import QMediaPlayer
        from faster_whisper import WhisperModel
        from docx import Document
        from reportlab.pdfgen import canvas
        from openpyxl import Workbook
        from quality import metrics
        from privacy import redact
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        app=QApplication([]); player=QMediaPlayer()
        for binary in ("ffmpeg","ffprobe"):
            subprocess.run([binary,"-version"],check=True,capture_output=True,timeout=30)
        if metrics("test","test")["wer"]!=0: return 1
        if "example.com" in str(redact({"segments":[{"start":0,"end":1,"text":"jan@example.com"}]})): return 1
        print("Installed self-test OK"); return 0
    if len(sys.argv)>1 and sys.argv[1]=="--version":
        print(VERSION); return 0
    if len(sys.argv)>2 and sys.argv[1]=="--worker":
        mode=sys.argv[2]; sys.argv=[sys.argv[0]]+sys.argv[3:]
        if mode=="timeline":
            from timeline import main
        elif mode=="audio":
            from recovery import main
        elif mode=="single":
            from transcription import main
        elif mode=="analysis":
            from ai_analysis import main
        elif mode=="speakers":
            from diarization import main
        else: return 2
        return main()
    return None

def gui():
    from PySide6.QtCore import QProcess,QSettings,Qt,QUrl
    from PySide6.QtGui import QDesktopServices,QPalette,QColor
    from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QPushButton,QLineEdit,QComboBox,QSpinBox,QLabel,QPlainTextEdit,QFileDialog,QMessageBox,QTableWidget,QTableWidgetItem,QTabWidget,QProgressBar,QHeaderView)
    app=QApplication(sys.argv); app.setOrganizationName("WebMisja.pl");app.setApplicationName("Transcription Studio")
    settings=QSettings()
    class Window(QMainWindow):
        def __init__(self):
            super().__init__();self.setWindowTitle("WebMisja Transcription Studio "+VERSION);self.resize(1100,760)
            self.proc=QProcess(self);self.proc.setProcessChannelMode(QProcess.MergedChannels)
            self.proc.readyReadStandardOutput.connect(self.read_log);self.proc.finished.connect(self.finished);self.proc.errorOccurred.connect(self.error)
            self.buffer="";self.mode="";self.buttons=[]
            self.tabs=QTabWidget();self.setCentralWidget(self.tabs)
            self.page=QWidget();self.form=QFormLayout(self.page);self.tabs.addTab(self.page,"Transkrypcja / Transcription")
            self.audio=self.pathfield("Nagranie / Audio",False)
            self.output=self.pathfield("Katalog / Output",True,str(settings.value("output",str(Path.home()/"TranscriptionStudio"/"Projects"))))
            self.project=self.pathfield("Projekt / Project",True)
            self.model=self.combo("Model",["large-v3","turbo","medium","small","base","tiny"],"model")
            self.device=self.combo("Urządzenie / Device",["cpu","cuda"],"device")
            self.language=self.combo("Język nagrania / Speech language",["pl","en","de","uk","fr","es"],"language")
            self.chunk=QSpinBox();self.chunk.setRange(30,600);self.chunk.setValue(120);self.form.addRow("Segment [s]",self.chunk)
            self.pad=QSpinBox();self.pad.setRange(0,10);self.pad.setValue(3);self.form.addRow("Margines / Padding [s]",self.pad)
            self.action("Pobierz model / Download model",lambda:self.start("timeline",["--install-model","--model",self.model.currentText()]))
            self.action("Oczyść audio / Clean audio",lambda:self.new_job("audio"))
            self.action("Transkrypcja szybka / Single pass",lambda:self.new_job("single"))
            self.action("Transkrypcja 4 przebiegi / Four passes",lambda:self.new_job("timeline"))
            self.action("Wznów / Resume",self.resume)
            self.config=self.pathfield("Model diarizacji / Config YAML",False)
            self.turns=self.pathfield("Alternatywnie / Turns JSON",False)
            self.count=QSpinBox();self.count.setRange(0,100);self.count.setSpecialValueText("Auto");self.form.addRow("Rozmówcy / Speakers",self.count)
            self.action("Rozróżnij głosy / Diarize",self.speakers)
            self.theme=self.combo("Motyw / Theme",["system","dark","light"],"theme");self.theme.currentTextChanged.connect(self.apply_theme);self.apply_theme(self.theme.currentText())
            self.action("Sprawdź zależności / Diagnostics",self.diagnostics)
            self.action("Otwórz folder / Open folder",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(self.project.text())) if Path(self.project.text()).is_dir() and self.project.text() else None)
            self.log=QPlainTextEdit();self.log.setReadOnly(True);self.log.setMaximumBlockCount(3000);self.tabs.addTab(self.log,"Dziennik / Log")
            from editor import create_editor
            self.editor=create_editor(self);self.tabs.addTab(self.editor,"Edytor / Editor")
            self.action("Wczytaj wynik / Load result",self.show_result)
            self.action("Analiza AI / AI analysis",self.analyze_ai)
            self.action("Prywatność / Privacy",self.privacy_tools)
            self.stop=QPushButton("Zatrzymaj / Stop");self.stop.setEnabled(False);self.stop.clicked.connect(self.cancel);self.form.addRow(self.stop)
            from projects import Library
            self.library=Library(Path.home()/"TranscriptionStudio"/"library.sqlite3")
            self.job_id=None;self.queue_active=False
            self.library_page=QWidget();lib=QVBoxLayout(self.library_page)
            self.library_search=QLineEdit();self.library_search.setPlaceholderText("Szukaj projektu");lib.addWidget(self.library_search)
            self.library_table=QTableWidget(0,3);self.library_table.setHorizontalHeaderLabels(["Nagranie","Status","Katalog"]);self.library_table.setEditTriggers(QTableWidget.NoEditTriggers);self.library_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch);lib.addWidget(self.library_table)
            self.job_table=QTableWidget(0,4);self.job_table.setHorizontalHeaderLabels(["ID","Tryb","Status","Aktualizacja"]);self.job_table.setEditTriggers(QTableWidget.NoEditTriggers);lib.addWidget(self.job_table)
            for label,fn in [("Odśwież",self.refresh_library),("Otwórz projekt",self.open_library),("Dodaj nagrania do kolejki",self.enqueue_files),("Uruchom kolejkę",self.run_queue),("Wstrzymaj kolejkę",self.pause_queue)]:
                b=QPushButton(label);b.clicked.connect(fn);lib.addWidget(b)
            self.library_search.textChanged.connect(self.refresh_library);self.tabs.insertTab(0,self.library_page,"Projekty / Projects");self.refresh_library()
            self.progress=QProgressBar();self.progress.setRange(0,1);self.progress.setValue(0);self.statusBar().addPermanentWidget(self.progress)
        def privacy_tools(self):
            from PySide6.QtWidgets import QInputDialog
            from privacy import redact,manifest,verify_manifest,verify_source,write_new,audit
            from editor import load_document
            import uuid
            try:
                if not self.project.text():return self.warn("Wybierz projekt")
                if self.editor.dirty:return self.warn("Zapisz korekty")
                p=Path(self.project.text()).resolve(strict=True)
                option,ok=QInputDialog.getItem(self,"Prywatność","Operacja",["Kopia z redakcją","Zapisz manifest SHA-256","Sprawdź manifest SHA-256"],0,False)
                if not ok:return
                if option=="Kopia z redakcją":
                    _,data=load_document(p);verify_source(p,data)
                    terms,ok=QInputDialog.getMultiLineText(self,"Redakcja","Dodatkowe dane do usunięcia (jeden termin w wierszu)")
                    if not ok:return
                    target=p/"privacy"/("redacted-"+uuid.uuid4().hex+".json")
                    write_new(target,redact(data,terms.splitlines()))
                    message="Zapisano kopię wymagającą ręcznej kontroli: "+str(target)
                elif option=="Zapisz manifest SHA-256":
                    target=p/"privacy"/("manifest-"+uuid.uuid4().hex+".json")
                    write_new(target,manifest(p));message=str(target)
                else:
                    file,_=QFileDialog.getOpenFileName(self,"Manifest",str(p/"privacy"),"JSON (*.json)")
                    if not file:return
                    result=verify_manifest(p,json.loads(Path(file).read_text(encoding="utf-8")))
                    message=json.dumps(result,ensure_ascii=False,indent=2)
                audit(Path.home()/"TranscriptionStudio","privacy_operation",p.name)
                self.log.appendPlainText(message);self.tabs.setCurrentWidget(self.log)
            except Exception as e:self.warn(str(e))
        def analyze_ai(self):
            from PySide6.QtWidgets import QInputDialog
            from ai_analysis import TASKS
            if not self.project.text():return self.warn("Wybierz projekt")
            if self.editor.dirty:return self.warn("Zapisz korekty przed analizą")
            model,ok=QInputDialog.getText(self,"Ollama","Nazwa lokalnego modelu (np. qwen2.5:7b)")
            if not ok or not model.strip():return
            task,ok=QInputDialog.getItem(self,"Analiza AI","Zadanie",list(TASKS),0,False)
            if not ok:return
            question=""
            if task=="question":
                question,ok=QInputDialog.getText(self,"Pytanie","Pytanie do stenogramu")
                if not ok or not question.strip():return
            self.start("analysis",[self.project.text(),"--model",model.strip(),"--task",task,"--question",question])
        def refresh_library(self):
            self.library.scan(self.output.text())
            q=self.library_search.text().casefold();rows=[r for r in self.library.list() if q in (r[0]+" "+r[1]).casefold()]
            self.library_table.setRowCount(len(rows))
            for i,r in enumerate(rows):
                for j,v in enumerate([r[1],r[2],r[0]]):self.library_table.setItem(i,j,QTableWidgetItem(v))
            jobs=self.library.jobs();self.job_table.setRowCount(len(jobs))
            for i,r in enumerate(jobs):
                for j,v in enumerate(r):self.job_table.setItem(i,j,QTableWidgetItem(str(v)))
        def open_library(self):
            r=self.library_table.currentRow()
            if r>=0:self.project.setText(self.library_table.item(r,2).text());self.show_result()
        def enqueue_files(self):
            files,_=QFileDialog.getOpenFileNames(self,"Dodaj nagrania")
            for f in files:self.library.enqueue("timeline",[f,"--output",self.output.text()]+self.args()+self.timing())
            self.refresh_library()
        def run_queue(self):
            if self.proc.state()!=QProcess.NotRunning:return
            job=self.library.next()
            if not job:self.queue_active=False;return
            self.queue_active=True;self.job_id,mode,args=job;self.library.status(self.job_id,"running");self.refresh_library();self.start(mode,args)
        def pause_queue(self):
            self.queue_active=False
        def pathfield(self,label,directory,default=""):
            edit=QLineEdit(default);edit.setAccessibleName(label);b=QPushButton("Wybierz / Browse");b.setAccessibleName(label+" Browse")
            def pick():
                value=QFileDialog.getExistingDirectory(self,label) if directory else QFileDialog.getOpenFileName(self,label)[0]
                if value:edit.setText(value)
            b.clicked.connect(pick);w=QWidget();l=QHBoxLayout(w);l.setContentsMargins(0,0,0,0);l.addWidget(edit);l.addWidget(b);self.form.addRow(label,w);return edit
        def combo(self,label,values,key):
            c=QComboBox();c.addItems(values);c.setAccessibleName(label);c.setCurrentText(str(settings.value(key,values[0])));c.currentTextChanged.connect(lambda v:settings.setValue(key,v));self.form.addRow(label,c);return c
        def action(self,label,fn):
            b=QPushButton(label);b.clicked.connect(fn);self.form.addRow(b);self.buttons.append(b)
        def apply_theme(self,theme):
            app.setPalette(app.style().standardPalette())
            if theme=="system":return
            p=QPalette();dark=theme=="dark"
            for role,c in [(QPalette.Window,"#202833" if dark else "#ffffff"),(QPalette.WindowText,"#f1f5f9" if dark else "#172033"),(QPalette.Base,"#111827" if dark else "#ffffff"),(QPalette.Text,"#f1f5f9" if dark else "#172033"),(QPalette.Button,"#334155" if dark else "#e2e8f0"),(QPalette.ButtonText,"#ffffff" if dark else "#172033"),(QPalette.Highlight,"#175b9b"),(QPalette.HighlightedText,"#ffffff")]:p.setColor(role,QColor(c))
            app.setPalette(p)
        def args(self):
            return ["--model",self.model.currentText(),"--device",self.device.currentText(),"--language",self.language.currentText()]
        def timing(self):return ["--chunk",str(self.chunk.value()),"--pad",str(self.pad.value())]
        def new_job(self,mode):
            if not Path(self.audio.text()).is_file():return self.warn("Wybierz plik / Select file")
            args=[self.audio.text(),"--output",self.output.text()]
            if mode=="audio":args+=["--no-open"]
            else:args+=self.args()
            if mode=="timeline":args+=self.timing()
            self.start(mode,args)
        def resume(self):
            try:
                p=Path(self.project.text());data=json.loads((p/"timeline-settings.json").read_text(encoding="utf-8"))
                self.start("timeline",["--resume",str(p),"--model",data["model"],"--device",data["device"],"--language",data["language"],"--chunk",str(data["chunk"]),"--pad",str(data["pad"])])
            except Exception as e:self.warn(str(e))
        def speakers(self):
            if not (Path(self.project.text())/"transcript.json").is_file():return self.warn("Brak transkrypcji / No transcript")
            args=[self.project.text(),"--device",self.device.currentText()]
            if self.turns.text():args+=["--turns",self.turns.text()]
            elif self.config.text():args+=["--model-dir",self.config.text()]
            else:return self.warn("Wybierz model lub turns JSON")
            if self.count.value():args+=["--speakers",str(self.count.value())]
            self.start("speakers",args)
        def start(self,mode,args):
            if self.proc.state()!=QProcess.NotRunning:return
            settings.setValue("output",self.output.text());self.buffer="";self.mode=mode;self.log.clear()
            base=Path(__file__).resolve().parent
            if mode=="speakers" and "--turns" not in args:
                # Heavy neural dependencies stay isolated from the frozen GUI.
                root=Path(str(settings.value("speaker_root",str(Path(sys.executable).parent if getattr(sys,"frozen",False) else base))))
                worker=root/"diarization.py";python=root/".venv-speakers"/"Scripts"/"python.exe"
                if not python.is_file() or not worker.is_file():
                    chosen=QFileDialog.getExistingDirectory(self,"Wybierz folder źródeł z Install-Speakers.cmd / Speaker source folder")
                    if not chosen:return
                    root=Path(chosen);worker=root/"diarization.py";python=root/".venv-speakers"/"Scripts"/"python.exe"
                    if not python.is_file() or not worker.is_file():return self.warn("Uruchom Install-Speakers.cmd w folderze źródeł")
                    settings.setValue("speaker_root",str(root))
                program=str(python);argv=[str(worker)]+args
            else:
                program=sys.executable;argv=([] if getattr(sys,"frozen",False) else ["-u",str(Path(__file__).resolve())])+["--worker",mode]+args
            from PySide6.QtCore import QProcessEnvironment
            env=QProcessEnvironment.systemEnvironment();env.insert("PYTHONUTF8","1");env.insert("PYTHONUNBUFFERED","1");self.proc.setProcessEnvironment(env)
            for b in self.buttons:b.setEnabled(False)
            self.stop.setEnabled(True);self.progress.setRange(0,0);self.tabs.setCurrentWidget(self.log);self.proc.start(program,argv)
        def read_log(self):
            self.buffer+=bytes(self.proc.readAllStandardOutput()).decode("utf-8",errors="replace")
            while "\n" in self.buffer:
                line,self.buffer=self.buffer.split("\n",1);line=line.strip();self.log.appendPlainText(line)
                candidate=line.removeprefix("Project: ")
                try:
                    p=Path(candidate)
                    if p.is_file() and p.name in ("transcript.txt","stenogram.csv"):self.project.setText(str(p.parent))
                    elif p.is_dir() and (p/"report.json").is_file():self.project.setText(str(p))
                except OSError:pass
        def reset(self):
            for b in self.buttons:b.setEnabled(True)
            self.stop.setEnabled(False);self.progress.setRange(0,1)
        def finished(self,code,status):
            self.read_log()
            if self.buffer:self.log.appendPlainText(self.buffer);self.buffer=""
            self.reset();self.progress.setValue(int(code==0 and status==QProcess.NormalExit));self.statusBar().showMessage("Zakończono / Finished" if code==0 and status==QProcess.NormalExit else "Przerwano lub błąd / Failed or stopped")
            if self.job_id is not None:
                self.library.status(self.job_id,"done" if code==0 and status==QProcess.NormalExit else "interrupted");self.job_id=None
                if code!=0 or status!=QProcess.NormalExit:self.queue_active=False
            self.refresh_library()
            if self.queue_active:
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0,self.run_queue)
            elif code==0 and status==QProcess.NormalExit and self.mode in ("timeline","single","speakers"):self.show_result()
            elif code==0 and status==QProcess.NormalExit and self.mode=="analysis":
                try:
                    p=Path(self.log.toPlainText().strip().splitlines()[-1]);data=json.loads(p.read_text(encoding="utf-8"));self.log.appendPlainText("\n"+data["notice"]+"\n"+data["answer"]+"\nNieprawidłowe odwołania: "+str(data["invalid_references"]))
                except Exception as e:self.warn(str(e))
        def error(self,error):
            self.log.appendPlainText(self.proc.errorString())
            if self.proc.state()==QProcess.NotRunning:
                self.reset();self.queue_active=False
                if self.job_id is not None:self.library.status(self.job_id,"interrupted");self.job_id=None;self.refresh_library()
        def cancel(self):
            if QMessageBox.question(self,"Stop","Przerwać proces? Zapisane checkpointy pozostaną. / Stop process?") == QMessageBox.Yes:self.proc.kill()
        def closeEvent(self,event):
            if self.proc.state()!=QProcess.NotRunning:
                self.warn("Najpierw zatrzymaj zadanie / Stop job first");event.ignore()
            elif self.editor.confirm():self.library.close();event.accept()
            else:event.ignore()
        def warn(self,s):QMessageBox.warning(self,"WebMisja",s)
        def diagnostics(self):
            self.log.appendPlainText("\n".join(f"{n}: {shutil.which(n) or 'MISSING'}" for n in ("ffmpeg","ffprobe","py")));self.tabs.setCurrentWidget(self.log)
        def show_result(self):
            try:
                if not self.project.text():return self.warn("Wybierz projekt")
                if self.editor.open(Path(self.project.text())):self.tabs.setCurrentWidget(self.editor)
            except Exception as e:self.warn(str(e))
    w=Window();w.show();return app.exec()
if __name__=="__main__":
    result=dispatch();sys.exit(gui() if result is None else result)
