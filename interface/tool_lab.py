"""Local coding workspace. Experimental code is not a registered Noodle tool."""
import json
import time
import re
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                               QPlainTextEdit, QMessageBox)
from core.model import OllamaClient
from core.chat import cpu_temperature
from core.tool_lab import check_cases, evaluate, extract_source, DEFAULT_SPEC, DEFAULT_CASES

class LabWorker(QThread):
    progress = Signal(str)
    result = Signal(object)
    def __init__(self, model, spec, cases, parent=None):
        super().__init__(parent); self.model=model; self.spec=spec; self.cases=cases
    def generate(self, messages):
        t=cpu_temperature()
        if t is not None and t>=90:
            while t>80:
                if self.isInterruptionRequested(): raise InterruptedError('Stopped')
                self.progress.emit(f'Cooling CPU · {t:.0f}°C'); time.sleep(2); t=cpu_temperature()
                if t is None: raise RuntimeError('CPU temperature sensor unavailable')
        self.progress.emit('Generating Python code…')
        parts=[]; done=None
        stream=OllamaClient().stream(self.model,messages,num_predict=2048)
        try:
            for kind,value in stream:
                if self.isInterruptionRequested(): raise InterruptedError('Stopped')
                if kind=='text': parts.append(value)
                elif kind=='done': done=value
        finally: stream.close()
        if done!='stop': raise RuntimeError('Model generation incomplete: '+str(done))
        return extract_source(''.join(parts))
    def run(self):
        try:
            from core.tool_lab import sandbox_preflight
            self.progress.emit('Checking isolated execution environment…'); sandbox_preflight()
            messages=[{'role':'system','content':'Write only a Python function named solve and any needed imports. No Markdown or explanations. Pure data transformations only. No filesystem, network, subprocesses, or side effects. Do not modify the input. Standard library allowed: collections, heapq, itertools, math, re, functools, bisect, typing, operator, string.'},{'role':'user','content':self.spec}]
            attempts=[]
            for i in range(2):
                source=self.generate(messages); self.progress.emit('Running tests in the sandbox…')
                try: report=evaluate(source,self.cases)
                except ValueError as e: report={'passed':0,'total':len(self.cases),'error':str(e)}
                attempts.append({'source':source,'report':report})
                if report['passed']==report['total'] or self.isInterruptionRequested(): break
                messages += [{'role':'assistant','content':source},{'role':'user','content':'Repair your code. Return the complete corrected function only. Test execution feedback: '+json.dumps(report)[:2200]}]
            self.result.emit({'attempts':attempts})
        except Exception as e: self.result.emit({'error':str(e)})

class ToolLab(QDialog):
    def __init__(self, model, parent=None):
        super().__init__(parent); self.model=model; self.worker=None
        self.setWindowTitle('Noodle · Tool Lab'); self.resize(780,730)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel('Experimental Python tools · local only · never auto-installed'))
        layout.addWidget(QLabel('Tool specification (write a pure function named solve)'))
        self.spec=QPlainTextEdit(DEFAULT_SPEC); self.spec.setMaximumHeight(110); layout.addWidget(self.spec)
        layout.addWidget(QLabel('Tests: JSON list of [arguments, expected result] pairs. Initial generation does not see tests.'))
        self.cases=QPlainTextEdit(json.dumps(DEFAULT_CASES,indent=2)); self.cases.setMaximumHeight(170); layout.addWidget(self.cases)
        controls=QHBoxLayout(); self.go=QPushButton('Generate & test'); self.stop=QPushButton('Stop'); self.stop.setEnabled(False); controls.addWidget(self.go); controls.addWidget(self.stop); layout.addLayout(controls)
        self.status=QLabel('Ready'); self.status.setWordWrap(True); layout.addWidget(self.status)
        layout.addWidget(QLabel('Generated source (draft)')); self.code=QPlainTextEdit(); self.code.setReadOnly(True); layout.addWidget(self.code,2)
        layout.addWidget(QLabel('Execution results')); self.report=QPlainTextEdit(); self.report.setReadOnly(True); layout.addWidget(self.report,1)
        self.go.clicked.connect(self.start); self.stop.clicked.connect(self.cancel)
    def start(self):
        if self.worker: return
        try:
            spec=self.spec.toPlainText().strip(); cases=check_cases(self.cases.toPlainText())
            if not spec or len(spec)>4000: raise ValueError('Enter a specification of 1–4000 characters.')
        except (ValueError,TypeError) as e: QMessageBox.warning(self,'Tool Lab',str(e)); return
        self.go.setEnabled(False); self.stop.setEnabled(True); self.spec.setEnabled(False); self.cases.setEnabled(False); self.code.clear(); self.report.clear()
        self.worker=LabWorker(self.model,spec,cases,self); self.worker.progress.connect(self.status.setText); self.worker.result.connect(self.show_result); self.worker.finished.connect(self.finished); self.worker.start()
    def cancel(self):
        if self.worker: self.worker.requestInterruption(); self.stop.setEnabled(False); self.status.setText('Stopping after the current response or test…')
    def show_result(self,result):
        if 'error' in result: self.status.setText(result['error']); return
        attempts=result['attempts']; last=attempts[-1]; self.code.setPlainText(last['source']); self.report.setPlainText(json.dumps([a['report'] for a in attempts],indent=2)); r=last['report']; self.status.setText(f"{r['passed']}/{r['total']} tests passed · {len(attempts)} attempt(s) · draft only")
    def finished(self):
        self.worker.deleteLater(); self.worker=None; self.go.setEnabled(True); self.stop.setEnabled(False); self.spec.setEnabled(True); self.cases.setEnabled(True)
    def reject(self):
        if self.worker: self.cancel(); return
        super().reject()
    def closeEvent(self,e):
        if self.worker: self.cancel(); e.ignore(); return
        super().closeEvent(e)
