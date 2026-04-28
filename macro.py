import os
import sys
import subprocess
import time
import json
import threading

# ==========================================
# 1. СИСТЕМА АВТО-УСТАНОВКИ
# ==========================================
def initialize_environment():
    marker = ".env_ready"
    if os.path.exists(marker): return
    libs = ["PyQt6", "pynput", "keyboard", "pyinstaller"]
    bat_name = "temp_setup.bat"
    with open(bat_name, "w", encoding="utf-8") as f:
        f.write("@echo off\ntitle Macro Pro - Setup\npip install PyQt6 pynput keyboard pyinstaller\necho done > .env_ready\nexit\n")
    subprocess.Popen(["cmd", "/c", bat_name], creationflags=subprocess.CREATE_NEW_CONSOLE).wait()
    if os.path.exists(bat_name): os.remove(bat_name)
    os.execv(sys.executable, [sys.executable] + sys.argv)

initialize_environment()

# ==========================================
# 2. ИМПОРТ И ЛОКАЛИЗАЦИЯ
# ==========================================
from PyQt6.QtWidgets import (QApplication, QMainWindow, QPushButton, QVBoxLayout, 
                             QWidget, QLabel, QTextEdit, QHBoxLayout, QFrame, 
                             QLineEdit, QFormLayout, QFileDialog, QMessageBox)
from PyQt6.QtCore import Qt, pyqtSignal, QObject
from pynput import mouse, keyboard as pynput_key
import keyboard as hotkey_lib

LANGS = {
    'RU': {
        'title': 'ULTRA MACRO PRO', 'rec': 'ЗАПИСЬ', 'stop': 'СТОП', 'play': 'ПУСК',
        'speed': 'Скорость:', 'exe': 'СОЗДАТЬ .EXE', 'hint': 'Пиши: ctrl+3, f8, space, alt'
    },
    'EN': {
        'title': 'ULTRA MACRO PRO', 'rec': 'RECORD', 'stop': 'STOP', 'play': 'PLAY',
        'speed': 'Speed:', 'exe': 'CREATE .EXE', 'hint': 'Type: ctrl+3, f8, space, alt'
    }
}

class Comm(QObject):
    log = pyqtSignal(str)
    done_exe = pyqtSignal(bool, str)

# ==========================================
# 3. ОСНОВНОЙ КЛАСС
# ==========================================
class UltraMacro(QMainWindow):
    def __init__(self):
        super().__init__()
        self.c = Comm()
        self.c.log.connect(lambda m: self.log_view.append(f"> {m}"))
        self.c.done_exe.connect(self.finish_exe)

        self.recording = False
        self.macro_data = []
        self.start_t = 0
        self.speed = 1.0
        self.lang = 'RU'
        
        self.mouse_c = mouse.Controller()
        self.key_c = pynput_key.Controller()
        
        self.init_ui()
        self.update_hk()

    def init_ui(self):
        self.setFixedSize(500, 700)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.bg = QFrame(self); self.bg.setGeometry(0, 0, 500, 700)
        self.bg.setStyleSheet("background-color: #0f0f17; border-radius: 15px; border: 1px solid #33334d;")
        layout = QVBoxLayout(self.bg)

        # Header
        t_bar = QHBoxLayout()
        self.btn_set = QPushButton("⚙"); self.btn_set.setFixedSize(35, 35)
        self.btn_set.setStyleSheet("color: #89b4fa; border: none; font-size: 20px;")
        self.btn_set.clicked.connect(lambda: self.set_panel.setVisible(not self.set_panel.isVisible()))
        self.lbl_t = QLabel(LANGS[self.lang]['title'])
        self.lbl_t.setStyleSheet("color: white; font-weight: bold;")
        btn_cls = QPushButton("✕"); btn_cls.setFixedSize(35, 35)
        btn_cls.setStyleSheet("color: #f38ba8; border: none; font-size: 18px;")
        btn_cls.clicked.connect(self.close)
        t_bar.addWidget(self.btn_set); t_bar.addStretch(); t_bar.addWidget(self.lbl_t); t_bar.addStretch(); t_bar.addWidget(btn_cls)
        layout.addLayout(t_bar)

        # Settings
        self.set_panel = QFrame(); self.set_panel.setVisible(False)
        self.set_panel.setStyleSheet("background-color: #181825; border-radius: 10px; padding: 10px;")
        s_lay = QFormLayout(self.set_panel)
        self.btn_lang = QPushButton("RU / EN"); self.btn_lang.clicked.connect(self.toggle_lang)
        self.in_speed = QLineEdit("1.0"); self.in_speed.textChanged.connect(self.set_speed)
        self.in_hk_rec = QLineEdit("F8"); self.in_hk_play = QLineEdit("F12")
        self.in_hk_rec.textChanged.connect(self.update_hk); self.in_hk_play.textChanged.connect(self.update_hk)
        self.lbl_hint = QLabel(LANGS[self.lang]['hint']); self.lbl_hint.setStyleSheet("color: #fab387; font-size: 10px;")
        s_lay.addRow("Lang:", self.btn_lang); s_lay.addRow("Speed:", self.in_speed)
        s_lay.addRow("Rec Key:", self.in_hk_rec); s_lay.addRow("Play Key:", self.in_hk_play); s_lay.addRow(self.lbl_hint)
        layout.addWidget(self.set_panel)

        self.log_view = QTextEdit(); self.log_view.setReadOnly(True)
        self.log_view.setStyleSheet("background-color: #050508; color: #a6e3a1; border-radius: 8px; border: none; font-family: 'Consolas';")
        layout.addWidget(self.log_view)

        self.btn_rec = self.make_btn(LANGS[self.lang]['rec'], "#f38ba8", self.toggle_rec)
        self.btn_play = self.make_btn(LANGS[self.lang]['play'], "#a6e3a1", self.run_macro)
        self.btn_exe = self.make_btn(LANGS[self.lang]['exe'], "#cba6f7", self.make_exe)
        layout.addWidget(self.btn_rec); layout.addWidget(self.btn_play); layout.addWidget(self.btn_exe)

    def make_btn(self, txt, col, fn):
        b = QPushButton(txt); b.clicked.connect(fn)
        b.setStyleSheet(f"QPushButton {{ background-color: {col}; color: #11111b; border-radius: 8px; padding: 12px; font-weight: bold; margin-top: 5px; }}")
        return b

    def toggle_lang(self):
        self.lang = 'EN' if self.lang == 'RU' else 'RU'
        self.lbl_t.setText(LANGS[self.lang]['title']); self.btn_rec.setText(LANGS[self.lang]['rec'])
        self.btn_play.setText(LANGS[self.lang]['play']); self.btn_exe.setText(LANGS[self.lang]['exe'])
        self.lbl_hint.setText(LANGS[self.lang]['hint'])

    def set_speed(self, v):
        try: self.speed = max(float(v), 0.0001)
        except: self.speed = 1.0

    def update_hk(self):
        try:
            hotkey_lib.unhook_all()
            hotkey_lib.add_hotkey(self.in_hk_rec.text().lower(), self.toggle_rec)
            hotkey_lib.add_hotkey(self.in_hk_play.text().lower(), self.run_macro)
        except: pass

    # --- RECORD ENGINE ---
    def on_p(self, key):
        if not self.recording: return
        try: val = key.char if hasattr(key, 'char') and key.char else str(key)
        except: val = str(key)
        self.macro_data.append({'t':'kd','k':val,'dt':time.time()-self.start_t})

    def on_r(self, key):
        if not self.recording: return
        try: val = key.char if hasattr(key, 'char') and key.char else str(key)
        except: val = str(key)
        self.macro_data.append({'t':'ku','k':val,'dt':time.time()-self.start_t})

    def toggle_rec(self):
        if not self.recording:
            self.recording, self.macro_data, self.start_t = True, [], time.time()
            self.btn_rec.setText(LANGS[self.lang]['stop'])
            self.m_l = mouse.Listener(
                on_move=lambda x,y: self.macro_data.append({'t':'m','x':x,'y':y,'dt':time.time()-self.start_t}),
                on_click=lambda x,y,b,p: self.macro_data.append({'t':'c','x':x,'y':y,'b':str(b),'a':'p' if p else 'r','dt':time.time()-self.start_t}),
                on_scroll=lambda x,y,dx,dy: self.macro_data.append({'t':'s','x':x,'y':y,'dx':dx,'dy':dy,'dt':time.time()-self.start_t})
            )
            self.k_l = pynput_key.Listener(on_press=self.on_p, on_release=self.on_r)
            self.m_l.start(); self.k_l.start()
            self.c.log.emit("REC STARTED")
        else:
            self.recording = False
            self.btn_rec.setText(LANGS[self.lang]['rec'])
            self.m_l.stop(); self.k_l.stop()
            self.c.log.emit(f"SAVED: {len(self.macro_data)} events")

    # --- PLAYBACK ENGINE (FIXED) ---
    def run_macro(self):
        if self.macro_data: threading.Thread(target=self._play_logic, args=(self.macro_data, self.speed), daemon=True).start()

    def _play_logic(self, data, spd):
        st = time.time()
        for e in data:
            target = e['dt'] / spd
            while (time.time() - st) < target: time.sleep(0.0001)
            try:
                if e['t'] == 'm': self.mouse_c.position = (e['x'], e['y'])
                elif e['t'] == 'c':
                    btn = getattr(mouse.Button, e['b'].split('.')[-1])
                    self.mouse_c.press(btn) if e['a'] == 'p' else self.mouse_c.release(btn)
                elif e['t'] == 's': self.mouse_c.scroll(e['dx'], e['dy'])
                elif e['t'] == 'kd':
                    kv = e['k']
                    if len(kv) == 1: # Текстовый символ
                        self.key_c.type(kv)
                        time.sleep(0.01 / spd) # Микро-пауза для стабильности
                    else: # Системная клавиша
                        k = getattr(pynput_key.Key, kv.split('.')[-1]) if 'Key.' in kv else kv.replace("'", "")
                        self.key_c.press(k)
                elif e['t'] == 'ku':
                    kv = e['k']
                    if len(kv) > 1:
                        k = getattr(pynput_key.Key, kv.split('.')[-1]) if 'Key.' in kv else kv.replace("'", "")
                        self.key_c.release(k)
            except: pass
        self.c.log.emit("FINISHED")

    def make_exe(self):
        if not self.macro_data: return
        path, _ = QFileDialog.getSaveFileName(self, "Save EXE", "Macro.exe", "Executable (*.exe)")
        if not path: return
        self.c.log.emit("COMPILING...")
        threading.Thread(target=self.compiler_thread, args=(path,), daemon=True).start()

    def compiler_thread(self, target):
        try:
            # (Код для EXE - идентичен логике воспроизведения выше)
            script = f"""
import time, json, threading
from pynput import mouse, keyboard
m_c = mouse.Controller(); k_c = keyboard.Controller()
data = {json.dumps(self.macro_data)}
speed = {self.speed}
time.sleep(2)
st = time.time()
for e in data:
    target = e['dt'] / speed
    while (time.time() - st) < target: time.sleep(0.0001)
    try:
        if e['t'] == 'm': m_c.position = (e['x'], e['y'])
        elif e['t'] == 'c':
            btn = getattr(mouse.Button, e['b'].split('.')[-1])
            m_c.press(btn) if e['a'] == 'p' else m_c.release(btn)
        elif e['t'] == 's': m_c.scroll(e['dx'], e['dy'])
        elif e['t'] == 'kd':
            if len(e['k']) == 1: 
                k_c.type(e['k'])
                time.sleep(0.01 / speed)
            else:
                k = getattr(keyboard.Key, e['k'].split('.')[-1]) if 'Key.' in e['k'] else e['k'].replace("'", "")
                k_c.press(k)
        elif e['t'] == 'ku':
            if len(e['k']) > 1:
                k = getattr(keyboard.Key, e['k'].split('.')[-1]) if 'Key.' in e['k'] else e['k'].replace("'", "")
                k_c.release(k)
    except: pass
"""
            with open("temp.py", "w", encoding="utf-8") as f: f.write(script)
            subprocess.run(["pyinstaller", "--onefile", "--noconsole", "temp.py"], creationflags=subprocess.CREATE_NO_WINDOW)
            if os.path.exists("dist/temp.exe"):
                if os.path.exists(target): os.remove(target)
                os.rename("dist/temp.exe", target)
                self.c.done_exe.emit(True, target)
        except Exception as e: self.c.done_exe.emit(False, str(e))
        finally:
            for d in ["build", "dist"]:
                if os.path.exists(d): subprocess.run(["rmdir", "/s", "/q", d], shell=True)
            for f in ["temp.py", "temp.spec"]:
                if os.path.exists(f): os.remove(f)

    def finish_exe(self, s, m): QMessageBox.information(self, "EXE", "Success!" if s else f"Error: {m}")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton: self.old_pos = event.globalPosition().toPoint()
    def mouseMoveEvent(self, event):
        if hasattr(self, 'old_pos'):
            delta = event.globalPosition().toPoint() - self.old_pos
            self.move(self.x() + delta.x(), self.y() + delta.y())
            self.old_pos = event.globalPosition().toPoint()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = UltraMacro(); window.show()
    sys.exit(app.exec())