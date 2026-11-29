"""WebMisja Transcription Studio desktop shell."""
import sys, json, os, shutil
from pathlib import Path
VERSION="0.9.0"

def dispatch():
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
            self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(["Czas / Time","Wypowiedź / Text","Osoba / Speaker","Review"]);self.table.setEditTriggers(QTableWidget.NoEditTriggers);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.tabs.addTab(self.table,"Stenogram / Transcript")
            self.action("Wczytaj wynik / Load result",self.show_result)
            self.stop=QPushButton("Zatrzymaj / Stop");self.stop.setEnabled(False);self.stop.clicked.connect(self.cancel);self.form.addRow(self.stop)
            self.progress=QProgressBar();self.progress.setRange(0,1);self.progress.setValue(0);self.statusBar().addPermanentWidget(self.progress)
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
            if code==0 and status==QProcess.NormalExit and self.mode in ("timeline","single","speakers"):self.show_result()
        def error(self,error):
            self.log.appendPlainText(self.proc.errorString())
            if self.proc.state()==QProcess.NotRunning:self.reset()
        def cancel(self):
            if QMessageBox.question(self,"Stop","Przerwać proces? Zapisane checkpointy pozostaną. / Stop process?") == QMessageBox.Yes:self.proc.kill()
        def closeEvent(self,event):
            if self.proc.state()!=QProcess.NotRunning:
                self.warn("Najpierw zatrzymaj zadanie / Stop job first");event.ignore()
            else:event.accept()
        def warn(self,s):QMessageBox.warning(self,"WebMisja",s)
        def diagnostics(self):
            self.log.appendPlainText("\n".join(f"{n}: {shutil.which(n) or 'MISSING'}" for n in ("ffmpeg","ffprobe","py")));self.tabs.setCurrentWidget(self.log)
        def show_result(self):
            try:
                p=Path(self.project.text());f=p/"stenogram.json"
                if not f.exists():f=p/"transcript.json"
                data=json.loads(f.read_text(encoding="utf-8"));rows=data["segments"];names=data.get("speaker_names",{})
                self.table.setRowCount(len(rows))
                for i,r in enumerate(rows):
                    for j,v in enumerate([f"{r['start']:.2f} – {r['end']:.2f}",r["text"],names.get(r.get("speaker","?"),r.get("speaker","?")),"!" if r.get("review") else ""]):self.table.setItem(i,j,QTableWidgetItem(str(v)))
                self.tabs.setCurrentWidget(self.table)
            except Exception as e:self.warn(str(e))
    w=Window();w.show();return app.exec()
if __name__=="__main__":
    result=dispatch();sys.exit(gui() if result is None else result)
