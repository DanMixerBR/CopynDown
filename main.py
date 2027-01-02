import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import webbrowser
import zipfile
import ctypes

import requests
from PySide6.QtCore import Qt, QTimer, Signal, qInstallMessageHandler
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QPainter, QColor, QImage, QPixmap, QTextCursor, QFontMetrics

def qt_message_handler(mode, context, message):
    filtros = [
        "QThreadStorage", 
        "QFont::setPointSize", 
        "zwp_text_input_v3_leave",
        "must be a top level window"
    ]

    if not any(f in message for f in filtros):
        sys.stdout.write(f"{message}\n")

qInstallMessageHandler(qt_message_handler)

from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QFrame,
    QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPushButton,
    QProgressBar, QRadioButton, QScrollArea, QSizePolicy, QStackedWidget,
    QTextEdit, QVBoxLayout, QWidget, QFileDialog, QMessageBox, QSystemTrayIcon
)

if getattr(sys, 'frozen', False):
    base_dir = os.path.dirname(os.path.realpath(sys.executable))
else:
    base_dir = os.path.dirname(os.path.abspath(__file__))

bin_path = os.path.join(base_dir, "bin").replace("\\", "/")
os.environ["PATH"] = bin_path + os.pathsep + os.environ.get("PATH", "")

def format_display_path(path_str):
    if not path_str:
        return ""
    expanded = os.path.expanduser(path_str.strip())
    if not os.path.isabs(expanded):
        expanded = os.path.join(base_dir, expanded)
    expanded = os.path.abspath(expanded)
    if sys.platform == "win32":
        return expanded.replace("/", "\\")
    return expanded.replace("\\", "/")

CURRENT_THEME = "dark" 

THEMES = {
    "dark": {
        "bg": "#181a1f", "card": "#21252b", "input": "#15171b", "input2": "#16191f",
        "border": "#3a3f4b", "blue": "#1f538d", "blue_hover": "#2464aa", "blue_dark": "#14375e",
        "button": "#2c313a", "button_hover": "#353b46", "combo_button": "#2c3e50",
        "text": "#f0f4ff", "muted": "#9aa4b2", "muted2": "#7e8794", "danger": "#a94442",
        "success": "#2ea043", "warning": "#d29922",
    },
    "light": {
        "bg": "#ffffff", "card": "#f0f2f5", "input": "#ffffff", "input2": "#e4e6eb",
        "border": "#ccd0d5", "blue": "#3ba1ff", "blue_hover": "#288ce6", "blue_dark": "#1d4ed8",
        "button": "#f0f2f5", "button_hover": "#e4e6eb", "combo_button": "#e4e6eb", 
        "text": "#1c1e21", "muted": "#606770", "muted2": "#8d949e", "danger": "#ff5252",
        "success": "#2ecc71", "warning": "#f4b740",
    }
}
COLORS = THEMES[CURRENT_THEME]

APP_FONT_FAMILY = "Segoe UI" if sys.platform == "win32" else "Sans Serif"

def apply_theme_titlebar(window):
    if sys.platform == "win32":
        try:
            hwnd = window.winId().__int__()
            if CURRENT_THEME == "dark":
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(ctypes.c_int(0x001F1A18)), 4)
            else:
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(0)), 4)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(ctypes.c_int(0x00FFFFFF)), 4) 
        except Exception: pass

def center_window(window):
    # Verifica se a janela tem um "pai" (a janela principal do app)
    parent = window.parentWidget()
    
    if parent and parent.screen():
        # Se tiver, pega a tela exata onde a janela principal está no momento
        screen = parent.screen()
    elif window.screen():
        # Fallback para a tela onde a própria janela foi instanciada
        screen = window.screen()
    else:
        # Fallback de segurança para o monitor principal
        screen = QApplication.primaryScreen()
        
    screen_center = screen.availableGeometry().center()
    frame_geo = window.frameGeometry()
    frame_geo.moveCenter(screen_center)
    window.move(frame_geo.topLeft())

def set_app_icon(app):
    for icon_name in ("icon.ico", "icon.png", "logo.png"):
        icon_path = os.path.join(bin_path, "icons", icon_name).replace("\\", "/")
        if os.path.exists(icon_path):
            app.setWindowIcon(QIcon(icon_path))
            break

def load_app_font(app):
    global APP_FONT_FAMILY
    if sys.platform == "win32":
        APP_FONT_FAMILY = "Segoe UI"
        app.setFont(QFont(APP_FONT_FAMILY, 9))
        print("Using Windows system font:", APP_FONT_FAMILY)
        return

    font_path = os.path.join(bin_path, "Inter.ttf").replace("\\", "/")
    font_id = QFontDatabase.addApplicationFont(font_path) if os.path.exists(font_path) else -1

    if font_id != -1:
        families = QFontDatabase.applicationFontFamilies(font_id)
        APP_FONT_FAMILY = families[0] if families else APP_FONT_FAMILY
        print("External font loaded:", APP_FONT_FAMILY)
    else:
        print("External font not loaded. Using fallback font:", APP_FONT_FAMILY)

    app.setFont(QFont(APP_FONT_FAMILY, 9))

def apply_ui_ux_cursors(window):
    for widget_class in [QPushButton, QComboBox]:
        for widget in window.findChildren(widget_class):
            widget.setCursor(Qt.CursorShape.PointingHandCursor)
    for widget_class in [QCheckBox, QRadioButton]:
        for widget in window.findChildren(widget_class):
            widget.setCursor(Qt.CursorShape.PointingHandCursor)
            widget.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

def get_app_qss():
    return f"""
* {{ font-family: '{APP_FONT_FAMILY}'; font-size: 12px; color: {COLORS['text']}; outline: none; }}
QMainWindow, QDialog {{ background-color: {COLORS['bg']}; }}
QFrame#mainCard, QFrame#dialogCard {{ background-color: {COLORS['card']}; border-radius: 20px; }}
QFrame#navFrame, QFrame#settingsNavFrame {{ background-color: {COLORS['card']}; border-radius: 20px; }}
QFrame#inputFrame {{ background-color: {COLORS['input']}; border: 1px solid {COLORS['border']}; border-radius: 10px; }}
QLabel#title, QLabel#dialogTitle {{ font-size: 16px; font-weight: 700; color: {COLORS['text']}; }}
QLabel#version, QLabel#muted, QLabel#fieldLabel {{ color: {COLORS['muted']}; }}
QLabel#sectionTitle {{ font-size: 14px; font-weight: 700; color: {COLORS['text']}; }}
QPushButton {{ background-color: {COLORS['button']}; border: none; border-radius: 10px; padding: 8px 16px; min-height: 19px; font-size: 12px; }}
QPushButton:hover {{ background-color: {COLORS['button_hover']}; }}
QPushButton:disabled {{ color: {COLORS['muted2']}; background-color: {COLORS['input2']}; }}
QPushButton#primaryButton {{ background-color: {COLORS['blue']}; color: white; font-weight: 700; }}
QPushButton#primaryButton:hover {{ background-color: {COLORS['blue_hover']}; }}
QPushButton#primaryButton:disabled {{ background-color: {COLORS['input2']}; color: {COLORS['muted2']}; }}
QPushButton#dangerButton {{ background-color: {COLORS['combo_button']}; color: {COLORS['text']}; }}
QPushButton#dangerButton:hover {{ background-color: {COLORS['danger']}; color: white; }}
QPushButton#dangerButton:disabled {{ background-color: {COLORS['input']}; color: {COLORS['muted2']}; }}
QPushButton#browseButton {{ background-color: {COLORS['combo_button']}; color: {COLORS['text']}; }}
QPushButton#browseButton:hover {{ background-color: {COLORS['blue']}; color: white; }}
QPushButton#pill {{ background-color: transparent; color: {COLORS['muted']}; border-radius: 18px; padding: 8px 12px; font-weight: 700; min-width: 82px; min-height: 19px; }}
QPushButton#pill:hover {{ background-color: {COLORS['button_hover']}; }}
QPushButton#pill:checked {{ background-color: {COLORS['blue']}; color: white; }}
QPushButton#smallFooter {{ background-color: {COLORS['card']}; border-radius: 10px; padding: 8px 18px; }}
QPushButton#smallFooter:hover {{ background-color: {COLORS['button_hover']}; }}
QLineEdit {{ background-color: {COLORS['input']}; color: {COLORS['text']}; border: 1px solid {COLORS['border']}; border-radius: 4px; padding: 6px 8px; selection-background-color: {COLORS['blue']}; }}
QLineEdit#mainEntry {{ border: none; background-color: transparent; padding-left: 13px; }}
QComboBox {{ background-color: {COLORS['input']}; border: none; border-radius: 8px; padding: 8px 10px; min-height: 18px; }}
QComboBox#subtitleCombo {{ background-color: {COLORS['input']}; min-height: 16px; max-height: 16px; padding: 7px 10px; }}
QComboBox#subtitleCombo::drop-down {{ width: 34px; }}
QComboBox#cardCombo {{ background-color: {COLORS['input']}; }}
QComboBox:disabled {{ background-color: {COLORS['input2']}; color: {COLORS['muted2']}; }}
QComboBox::drop-down:disabled {{ background-color: {COLORS['input2']}; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right; width: 34px; border: none; border-top-right-radius: 8px; border-bottom-right-radius: 8px; background-color: {COLORS['combo_button']}; }}
QComboBox::drop-down:hover, QComboBox::drop-down:on {{ background-color: {COLORS['blue']}; }}
QComboBox::down-arrow {{ image: none; width: 0; height: 0; }}
QComboBox QAbstractItemView {{ background-color: {COLORS['input']}; color: {COLORS['text']}; border: 1px solid {COLORS['border']}; outline: 0; }}
QComboBox QAbstractItemView::item {{ background-color: {COLORS['input']}; color: {COLORS['text']}; }}
QComboBox QAbstractItemView::item:selected {{ background-color: {COLORS['blue']}; color: white; }}
QComboBox QAbstractItemView::item:hover {{ background-color: {COLORS['input2'] if CURRENT_THEME == 'light' else "#303030"}; color: {COLORS['text']}; }}
QCheckBox {{ spacing: 8px; color: {COLORS['text']}; }}
QCheckBox#fieldCheck {{ color: {COLORS['text']}; }}
QCheckBox#fieldCheck::indicator:unchecked {{ border: 2px solid {COLORS['muted2']}; background-color: transparent; }}
QCheckBox#fieldCheck::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 2px solid {COLORS['muted2']}; background-color: transparent; }}
QCheckBox#fieldCheck::indicator:unchecked:hover {{ border: 2px solid {COLORS['muted']}; background-color: {COLORS['input2']}; }}
QCheckBox#fieldCheck::indicator:checked {{ background-color: {COLORS['blue']}; border: 2px solid {COLORS['blue']}; }}
QCheckBox#fieldCheck::indicator:checked:hover {{ background-color: {COLORS['blue_hover']}; border: 2px solid {COLORS['blue_hover']}; }}
QCheckBox::indicator {{ width: 20px; height: 20px; border-radius: 5px; border: 2px solid {COLORS['muted']}; background-color: transparent; }}
QCheckBox::indicator:hover {{ border-color: {COLORS['text']}; }}
QCheckBox::indicator:checked {{ background-color: {COLORS['blue']}; border: 2px solid {COLORS['blue']}; }}
QCheckBox::indicator:checked:hover {{ background-color: {COLORS['blue_hover']}; border: 2px solid {COLORS['blue_hover']}; }}
QCheckBox:disabled {{ color: {COLORS['muted2']}; }}
QCheckBox::indicator:disabled {{ border-color: {COLORS['muted2']}; }}
QRadioButton {{ spacing: 8px; color: {COLORS['text']}; }}
QRadioButton::indicator {{ width: 14px; height: 14px; border-radius: 9px; border: 2px solid {COLORS['muted']}; background-color: transparent; }}
QRadioButton::indicator:hover {{ border-color: {COLORS['text']}; }}
QRadioButton::indicator:checked {{ width: 8px; height: 8px; border-radius: 9px; border: 5px solid {COLORS['blue']}; background-color: transparent; }}
QCheckBox#switch {{ spacing: 9px; color: {COLORS['muted']}; }}
QCheckBox#switch::indicator {{ width: 34px; height: 18px; border-radius: 9px; border: none; background-color: {COLORS['muted2']}; }}
QCheckBox#switch::indicator:unchecked {{ background-color: {COLORS['muted2']}; }}
QCheckBox#switch::indicator:unchecked:hover {{ background-color: {COLORS['muted']}; }}
QCheckBox#switch::indicator:checked {{ background-color: {COLORS['blue']}; }}
QCheckBox#switch::indicator:checked:hover {{ background-color: {COLORS['blue_hover']}; }}
QProgressBar {{ background-color: {COLORS['input']}; border: none; border-radius: 3px; height: 6px; text-align: center; }}
QProgressBar::chunk {{ background-color: {COLORS['blue']}; border-radius: 3px; }}
QTextEdit {{ background-color: {COLORS['input']}; color: {COLORS['text']}; border: none; border-radius: 6px; padding: 10px; font-family: 'Consolas'; font-size: 11px; selection-background-color: {COLORS['blue']}; }}
QScrollArea {{ border: none; background-color: transparent; }}
QScrollArea#settingsScroll, QScrollArea#settingsScroll > QWidget, QScrollArea#settingsScroll > QWidget > QWidget, QStackedWidget#settingsStack, QStackedWidget#settingsStack > QWidget {{ background-color: {COLORS['card']}; border: none; }}
QScrollBar:vertical {{ background-color: transparent; width: 10px; margin: 4px 0 4px 0; }}
QScrollBar::handle:vertical {{ background-color: {COLORS['muted']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QMenu {{ background-color: {COLORS['card']}; color: {COLORS['text']}; border: 1px solid {COLORS['border']}; padding: 4px; }}
QMenu::item {{ padding: 4px 24px; border-radius: 4px; }}
QMenu::item:selected {{ background-color: {COLORS['blue']}; color: white; }}
QMenu::item:disabled {{ color: {COLORS['muted2']}; background-color: transparent; }}
QMenu::separator {{ height: 1px; background-color: {COLORS['border']}; margin: 4px 0px; }}
"""

class ElidedLabel(QLabel):
    def paintEvent(self, event):
        painter = QPainter(self)
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        painter.drawText(self.rect(), self.alignment(), elided)

class PillButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._hovered = False
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(34)
        self.setMinimumWidth(95)
        self.setFlat(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
    def enterEvent(self, event): self._hovered = True; self.update(); super().enterEvent(event)
    def leaveEvent(self, event): self._hovered = False; self.update(); super().leaveEvent(event)
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect().adjusted(0, 0, -1, -1)
        radius = rect.height() / 2
        if not self.isEnabled(): bg_color, text_color = QColor(0, 0, 0, 0), QColor(COLORS["muted2"])
        elif self.isChecked(): bg_color, text_color = QColor(COLORS["blue"]), QColor("#ffffff")
        elif self._hovered: bg_color, text_color = QColor(COLORS["button_hover"]), QColor(COLORS["muted"])
        else: bg_color, text_color = QColor(0, 0, 0, 0), QColor(COLORS["muted"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg_color)
        painter.drawRoundedRect(rect, radius, radius)
        font = QFont(APP_FONT_FAMILY, 9)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(text_color)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())

class Switch(QCheckBox):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setObjectName("switch")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

class SegmentedTabs(QWidget):
    def __init__(self, tabs, stack, parent=None):
        super().__init__(parent)
        self.stack = stack
        self.buttons = []
        frame = QFrame()
        frame.setObjectName("settingsNavFrame")
        frame.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch(1); layout.addWidget(frame); layout.addStretch(1)
        nav = QHBoxLayout(frame)
        nav.setContentsMargins(3, 3, 3, 3); nav.setSpacing(3)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for index, tab in enumerate(tabs):
            btn = PillButton(tab)
            btn.setObjectName("pill")
            btn.setFixedWidth(90)
            btn.clicked.connect(lambda checked=False, i=index: self.stack.setCurrentIndex(i))
            nav.addWidget(btn); group.addButton(btn); self.buttons.append(btn)
        self.buttons[0].setChecked(True)

class LogsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_app = parent
        self.setWindowTitle("Execution Logs")
        self.setFixedSize(600, 430)
        
        self._build_ui()
        apply_theme_titlebar(self)
        center_window(self)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        self.text_box = QTextEdit()
        self.text_box.setReadOnly(True)
        self.text_box.document().setMaximumBlockCount(5000)
        layout.addWidget(self.text_box, 1)
        
        row = QHBoxLayout()
        clear = QPushButton("Clear log"); clear.setFixedWidth(100); clear.clicked.connect(self.main_app.clear_logs)
        copy = QPushButton("Copy all"); copy.setObjectName("primaryButton"); copy.setFixedWidth(100); copy.clicked.connect(self.main_app.copy_logs)
        row.addWidget(clear); row.addWidget(copy); row.addStretch(1)
        layout.addLayout(row)
        
        apply_ui_ux_cursors(self)
        
    def update_logs(self, log_list):
        self.text_box.setPlainText("\n".join(log_list) + "\n")
        self.text_box.moveCursor(QTextCursor.MoveOperation.End)

    def append_log(self, text):
        cursor = self.text_box.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(text + "\n")
        self.text_box.setTextCursor(cursor)
        self.text_box.verticalScrollBar().setValue(self.text_box.verticalScrollBar().maximum())

    def closeEvent(self, event):
        self.hide(); event.ignore()

class ManualSelectionDialog(QDialog):
    def __init__(self, url, base_cmd, out_tmpl, parent=None):
        super().__init__(parent)
        self.main_app = parent
        self.url = url
        self.base_cmd = base_cmd
        self.out_tmpl = out_tmpl
        self.is_video = (self.main_app.current_category == self.main_app.TAB_VID)
        self.allowed_formats = ["MP4", "MKV", "WEBM"] if self.is_video else ["M4A", "MP3", "FLAC", "WAV", "Opus"]
        
        self.setWindowTitle("Manual Format Selection")
        self.setFixedSize(750, 550)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        
        self._build_ui()
        apply_theme_titlebar(self)
        center_window(self)
        
        self.fetch_proc = None
        self._closed = False
        
        # Pula a etapa de presets e já inicia o carregamento de todos os formatos
        self.fetch_data_task()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        main_layout.addWidget(self.stack)

        # --- PÁGINA 1: LOADING ---
        page_loading = QWidget()
        load_layout = QVBoxLayout(page_loading)
        load_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_loading = QLabel("Fetching formats and thumbnail...")
        lbl_loading.setStyleSheet("font-size: 13px;")
        load_layout.addWidget(lbl_loading, 0, Qt.AlignmentFlag.AlignCenter)
        self.spinner = QProgressBar()
        self.spinner.setRange(0, 0)
        self.spinner.setFixedSize(300, 6)
        load_layout.addWidget(self.spinner, 0, Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(page_loading)

        # --- PÁGINA 2: ADVANCED CONTENT ---
        self.page_content = QWidget()
        self.content_layout = QVBoxLayout(self.page_content)
        self.content_layout.setContentsMargins(20, 20, 20, 20)
        self.content_layout.setSpacing(15)
        self.stack.addWidget(self.page_content)

        apply_ui_ux_cursors(self)

    def _kill_fetch_proc(self):
        proc, self.fetch_proc = self.fetch_proc, None
        if proc and proc.poll() is None:
            try:
                if self.main_app.is_windows:
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                        capture_output=True, startupinfo=self.main_app.startupinfo, timeout=2
                    )
                else:
                    import signal
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def reject(self):
        self._closed = True
        self._kill_fetch_proc()
        super().reject()

    def closeEvent(self, event):
        self._closed = True
        self._kill_fetch_proc()
        super().closeEvent(event)

    def fetch_data_task(self):
        def task():
            proc = None
            try:
                cmd_json = self.main_app.build_base_cmd(is_json=True, silent=True) + [
                    "--no-warnings", "--no-playlist", self.url
                ]
                kwargs = {
                    "stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
                    "text": True, "encoding": "utf-8", "errors": "replace",
                    "startupinfo": self.main_app.startupinfo
                }
                if not self.main_app.is_windows:
                    kwargs["preexec_fn"] = os.setsid

                proc = subprocess.Popen(cmd_json, **kwargs)
                self.fetch_proc = proc
                if self._closed:
                    self._kill_fetch_proc()
                    return

                stdout, stderr = proc.communicate(timeout=60)
                if self._closed:
                    return

                raw_out = (stdout or "").strip()
                if proc.returncode != 0 or not raw_out:
                    err_lines = [line.strip() for line in (stderr or "").splitlines() if line.strip()]
                    yt_errors = [re.sub(r"^ERROR:\s*", "", line) for line in err_lines if "ERROR:" in line]
                    detail = "\n".join(yt_errors or err_lines) or raw_out or f"yt-dlp exited with code {proc.returncode}."
                    self.main_app.safe_ui(self.handle_error, detail)
                    return

                video_data = json.loads(raw_out)
                if not isinstance(video_data, dict):
                    err_lines = [line.strip() for line in (stderr or "").splitlines() if line.strip()]
                    detail = "\n".join(err_lines) or "No format metadata returned for this URL."
                    self.main_app.safe_ui(self.handle_error, detail)
                    return

                if not self._closed:
                    self.main_app.safe_ui(self.build_content, video_data)
            except subprocess.TimeoutExpired:
                self._kill_fetch_proc()
                self.main_app.safe_ui(self.handle_error, "Request timed out after 60 seconds.")
            except Exception as e:
                if not self._closed:
                    self.main_app.safe_ui(self.handle_error, f"Failed to parse data: {e}")
            finally:
                if self.fetch_proc is proc:
                    self.fetch_proc = None
        threading.Thread(target=task, daemon=True).start()

    def handle_error(self, msg):
        if self._closed:
            return
        self.main_app.add_to_log(f"ERROR: {msg}")
        QMessageBox.critical(self, "Error", f"Failed to fetch data:\n{msg}")
        self.reject()

    def build_content(self, data):
        self.setUpdatesEnabled(False)
        try:
            self.spinner.setRange(0, 100)
            self.spinner.setValue(100)
            
            header_frame = QHBoxLayout()
            self.img_label = QLabel("Loading\nThumbnail...")
            self.img_label.setFixedSize(160, 90)
            self.img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.img_label.setStyleSheet(f"background-color: {COLORS['card']}; border-radius: 8px;")
            header_frame.addWidget(self.img_label)
            
            self.title_label = QLabel(data.get('title', 'Unknown Video'))
            self.title_label.setStyleSheet("font-size: 16px; font-weight: bold;")
            self.title_label.setWordWrap(True)
            header_frame.addWidget(self.title_label, 1)
            self.content_layout.addLayout(header_frame)

            if data.get('thumbnail'):
                def fetch_img():
                    try:
                        with requests.get(data['thumbnail'], stream=True, timeout=5, headers={"User-Agent": "Mozilla/5.0"}) as r:
                            if r.status_code == 200:
                                img = QImage()
                                img.loadFromData(r.content)
                                self.main_app.safe_ui(lambda: self.img_label.setPixmap(QPixmap.fromImage(img).scaled(160, 90, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)))
                    except: pass
                threading.Thread(target=fetch_img, daemon=True).start()

            lists_frame = QHBoxLayout()
            lists_frame.setSpacing(15)
            
            self.vid_group = QButtonGroup(self)
            self.aud_group = QButtonGroup(self)
            
            def create_list(title, group):
                card = QFrame()
                card.setStyleSheet(f"QFrame {{ background-color: {COLORS['card']}; border-radius: 10px; }}")
                lay = QVBoxLayout(card)
                lbl = QLabel(title)
                lbl.setStyleSheet("font-size: 14px; font-weight: bold;")
                lay.addWidget(lbl, 0, Qt.AlignmentFlag.AlignCenter)
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setMinimumHeight(274)
                content = QWidget()
                content.setStyleSheet("background-color: transparent;")
                scroll_lay = QVBoxLayout(content)
                scroll_lay.setAlignment(Qt.AlignmentFlag.AlignTop)
                rb_none = QRadioButton("None")
                rb_none.setProperty("fmt_id", "none")
                rb_none.setStyleSheet("font-size: 13px; padding: 4px 0px;")
                group.addButton(rb_none)
                scroll_lay.addWidget(rb_none)
                scroll.setWidget(content)
                lay.addWidget(scroll)
                return card, scroll_lay

            vid_card, vid_lay = create_list("Select Video", self.vid_group)
            aud_card, aud_lay = create_list("Select Audio", self.aud_group)

            for f in data.get('formats', []):
                fmt_id = f.get('format_id', 'N/A')
                ext = f.get('ext', 'N/A')
                vc = f.get('vcodec', 'none')
                ac = f.get('acodec', 'none')
                if 'mhtml' in ext or 'sb' in ext or (vc == 'none' and ac == 'none'): continue
                
                size = f.get('filesize') or f.get('filesize_approx') or 0
                size_str = f"{size / (1024 * 1024):.1f} MB" if size else "Unknown size"

                if vc == 'none' and ac != 'none':
                    rb = QRadioButton(f"ID: {fmt_id} | {ext.upper()} | {ac} | {size_str}")
                    rb.setStyleSheet("font-size: 13px; padding: 4px 0px;")
                    rb.setProperty("fmt_id", fmt_id)
                    rb.setProperty("vcodec", "none")
                    rb.setProperty("acodec", ac)
                    self.aud_group.addButton(rb)
                    aud_lay.addWidget(rb)
                elif vc != 'none':
                    res = f.get('resolution', 'Unknown')
                    if res == 'Unknown': res = f"{f.get('width', '?')}x{f.get('height', '?')}"
                    t_note = "[Video+Audio]" if ac != 'none' else "[Video Only]"
                    rb = QRadioButton(f"ID: {fmt_id} | {res} | {ext.upper()} | {vc} {t_note} | {size_str}")
                    rb.setStyleSheet("font-size: 13px; padding: 4px 0px;")
                    rb.setProperty("fmt_id", fmt_id)
                    rb.setProperty("vcodec", vc)
                    rb.setProperty("acodec", ac)
                    self.vid_group.addButton(rb)
                    vid_lay.addWidget(rb)

            lists_frame.addWidget(vid_card, 1)
            lists_frame.addWidget(aud_card, 1)
            self.content_layout.addLayout(lists_frame, 1)

            footer_box = QVBoxLayout()
            footer_box.setSpacing(8)

            footer = QHBoxLayout()
            footer.addWidget(QLabel("Output Format:"))

            self.format_combo = QComboBox()
            self.format_combo.setObjectName("cardCombo")
            self.format_combo.addItems(self.allowed_formats)
            self.format_combo.setFixedWidth(140)

            footer.addWidget(self.format_combo)
            footer.addStretch(1)

            btn_down = QPushButton("Download selected")
            btn_down.setObjectName("primaryButton")
            btn_down.setFixedSize(145, 35)
            btn_down.clicked.connect(self.start_download)
            footer.addWidget(btn_down)

            manual_subs_widget = QWidget()
            manual_subs_widget.setFixedHeight(30)
            manual_subs_widget.setVisible(self.is_video)

            manual_subs_row = QHBoxLayout(manual_subs_widget)
            manual_subs_row.setContentsMargins(0, 0, 0, 0)
            manual_subs_row.setSpacing(8)
            manual_subs_row.setAlignment(Qt.AlignmentFlag.AlignVCenter)

            video_cfg = self.main_app.config_data[self.main_app.TAB_VID]

            self.manual_switch_subtitles = Switch("Download subtitles")
            self.manual_switch_subtitles.setChecked(video_cfg.get("native_subs", False) or video_cfg.get("auto_subs", False))
            self.manual_switch_subtitles.setVisible(self.is_video)
            manual_subs_row.addWidget(self.manual_switch_subtitles, 0, Qt.AlignmentFlag.AlignLeft)

            manual_subs_row.addSpacing(8)

            self.manual_embed_check = QCheckBox("Embed subtitles")
            self.manual_embed_check.setObjectName("fieldCheck")
            self.manual_embed_check.setChecked(video_cfg.get("embed_subs", False))
            manual_subs_row.addWidget(self.manual_embed_check)

            manual_subs_row.addSpacing(8)

            manual_lang_label = QLabel("Lang:")
            manual_lang_label.setObjectName("fieldLabel")
            manual_subs_row.addWidget(manual_lang_label)

            self.manual_subs_lang_combo = QComboBox()
            self.manual_subs_lang_combo.setObjectName("subtitleCombo")
            self.manual_subs_lang_combo.addItems(list(self.main_app.lang_map.values())[1:])
            self.manual_subs_lang_combo.setFixedWidth(140)
            self.manual_subs_lang_combo.setCurrentText(self.main_app.lang_map.get(video_cfg.get("langs", "en"), "English"))
            manual_subs_row.addWidget(self.manual_subs_lang_combo)

            manual_subs_row.addSpacing(8)

            manual_trans_label = QLabel("Translate:")
            manual_trans_label.setObjectName("fieldLabel")
            manual_subs_row.addWidget(manual_trans_label)

            self.manual_subs_trans_combo = QComboBox()
            self.manual_subs_trans_combo.setObjectName("subtitleCombo")
            self.manual_subs_trans_combo.addItems(list(self.main_app.lang_map.values()))
            self.manual_subs_trans_combo.setFixedWidth(140)
            self.manual_subs_trans_combo.setCurrentText(self.main_app.lang_map.get(video_cfg.get("trans_langs", "none"), "None"))
            manual_subs_row.addWidget(self.manual_subs_trans_combo)

            manual_subs_row.addStretch(1)

            self.manual_subs_widgets = [self.manual_embed_check, manual_lang_label, self.manual_subs_lang_combo, manual_trans_label, self.manual_subs_trans_combo]

            def update_manual_subs():
                show_sub_options = self.is_video and self.manual_switch_subtitles.isChecked()
                for widget in self.manual_subs_widgets: widget.setVisible(show_sub_options)

            self.manual_switch_subtitles.toggled.connect(update_manual_subs)
            update_manual_subs()

            footer_box.addWidget(manual_subs_widget)
            footer_box.addLayout(footer)
            self.content_layout.addLayout(footer_box)
            self.stack.setCurrentIndex(1)
            
            apply_ui_ux_cursors(self)
            
        finally:
            self.setUpdatesEnabled(True)

    def get_manual_subtitle_cfg(self):
        cfg = self.main_app.config_data[self.main_app.TAB_VID].copy()
        if not self.manual_switch_subtitles.isChecked():
            cfg["native_subs"] = False
            cfg["auto_subs"] = False
            cfg["embed_subs"] = False
            return cfg
        cfg["native_subs"] = True
        cfg["auto_subs"] = True
        cfg["langs"] = self.main_app.rev_lang_map.get(self.manual_subs_lang_combo.currentText(), "en")
        cfg["trans_langs"] = self.main_app.rev_lang_map.get(self.manual_subs_trans_combo.currentText(), "none")
        cfg["embed_subs"] = self.manual_embed_check.isChecked()
        return cfg

    def start_download(self):
        vid_btn = self.vid_group.checkedButton()
        aud_btn = self.aud_group.checkedButton()
        vid = vid_btn.property("fmt_id") if vid_btn else None
        aud = aud_btn.property("fmt_id") if aud_btn else None
        
        if not vid and not aud:
            QMessageBox.critical(self, "Error", "Please select at least one Video or Audio track.")
            return
            
        if vid != "none" and aud != "none" and vid and aud: fmt = f"{vid}+{aud}"
        elif vid != "none" and vid: fmt = vid            
        elif aud != "none" and aud: fmt = aud
        else:
            QMessageBox.critical(self, "Error", "Invalid selection.")
            return

        vcodec = (vid_btn.property("vcodec") or "none").lower() if vid_btn and vid != "none" else "none"
        if aud_btn and aud != "none":
            acodec = (aud_btn.property("acodec") or "none").lower()
        elif vid_btn and vid != "none":
            acodec = (vid_btn.property("acodec") or "none").lower()
        else:
            acodec = "none"

        if self.main_app.current_category == self.main_app.TAB_AUD and acodec == "none":
            QMessageBox.critical(self, "Error", "Selected track has no audio stream.")
            return

        ext_final = self.format_combo.currentText().lower()
        
        is_video = self.is_video
        gen_cfg = self.main_app.config_data.get("General", {})
        base_path = os.path.expanduser(gen_cfg.get("video_path") if is_video else gen_cfg.get("audio_path"))
        full_out_tmpl = f"{base_path}/{self.out_tmpl}"
        
        cmd = self.base_cmd.copy()
        pending_logs = []
        
        if self.main_app.current_category == self.main_app.TAB_VID:
            cmd = self.main_app.add_subtitle_args(cmd, self.get_manual_subtitle_cfg())        
        
        if ext_final == "webm":
            cmd = [arg for arg in cmd if arg not in ("--embed-thumbnail", "--embed-subs")]
        elif ext_final == "wav":
            cmd = [arg for arg in cmd if arg not in ("--embed-thumbnail", "--embed-metadata", "--parse-metadata", "%(playlist_index|)s:%(track_number)s", "%(release_year,release_date,date,upload_date).4s:%(meta_date)s", "%(album_artist,creator,channel|)s:%(meta_album_artist)s")]

        if self.main_app.current_category == self.main_app.TAB_AUD: 
            cmd += ["-x", "-f", fmt, "--audio-format", ext_final, "-o", full_out_tmpl, self.url]
        else:
            needs_recode = False
            if vcodec == "none":
                needs_recode = True
            elif ext_final == "webm":
                vid_ok = any(k in vcodec for k in ("vp8", "vp9", "vp09", "av1", "av01"))
                aud_ok = (acodec == "none") or any(k in acodec for k in ("opus", "vorbis"))
                needs_recode = not (vid_ok and aud_ok)
            elif ext_final == "mp4":
                vid_ok = "vp8" not in vcodec
                aud_ok = (acodec == "none") or ("vorbis" not in acodec)
                needs_recode = not (vid_ok and aud_ok)

            if needs_recode:
                cmd += ["-f", fmt, "--merge-output-format", "mkv", "--recode-video", ext_final]
                if ext_final == "webm":
                    cmd += ["--postprocessor-args", "VideoConvertor:-c:v libvpx-vp9 -crf 30 -b:v 0 -c:a libopus"]
                pending_logs.append(f"[Auto-Fix] Incompatible codecs for {ext_final.upper()} remux. Recoding safely via FFmpeg.")
            else:
                cmd += ["-f", fmt, "--merge-output-format", ext_final, "--remux-video", ext_final]

            cmd += ["-o", full_out_tmpl, "-o", f"subtitle:{base_path}/subtitles/{self.out_tmpl}", self.url]

        self.main_app.run_command(cmd, task_name=self.url, task_logs=pending_logs, dest_folder=base_path)
        self.accept()

class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.main_app = parent
        self.cfg = parent.config_data
        self.setWindowTitle("Settings")
        self.setFixedSize(650, 550)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        
        self._build_ui()
        apply_theme_titlebar(self)
        center_window(self)

    def _build_ui(self):
        layout = QVBoxLayout(self); layout.setContentsMargins(10, 20, 10, 10); layout.setSpacing(12)
        title = QLabel("Settings"); title.setObjectName("dialogTitle"); title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        card = QFrame(); card.setObjectName("dialogCard"); layout.addWidget(card, 1)
        card_layout = QVBoxLayout(card); card_layout.setContentsMargins(20, 10, 20, 20); card_layout.setSpacing(18)

        stack = QStackedWidget()
        stack.setObjectName("settingsStack")
        
        # 1. Adicionado "About" nas Tabs
        tabs = SegmentedTabs(["General", "Media", "Conversion", "Network", "About"], stack)
        
        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setWidget(stack)
        
        card_layout.addWidget(tabs); card_layout.addWidget(scroll, 1)

        # 2. Adicionado o Widget About na Stack
        stack.addWidget(self._general_tab()); stack.addWidget(self._media_tab())
        stack.addWidget(self._conversion_tab()); stack.addWidget(self._network_tab()); stack.addWidget(self._about_tab())

        bottom = QHBoxLayout(); bottom.setContentsMargins(10, 2, 10, 0)
        restore = QPushButton("Restore defaults"); restore.setFixedWidth(140); restore.clicked.connect(self.restore_defaults)
        save = QPushButton("Save settings"); save.setObjectName("primaryButton"); save.setFixedWidth(140); save.clicked.connect(self.save_settings)
        bottom.addWidget(restore); bottom.addStretch(1); bottom.addWidget(save)
        layout.addLayout(bottom)
        
        apply_ui_ux_cursors(self)

    # Novo método da Tab About dentro do SettingsDialog
    def _about_tab(self):
        w = QWidget(); layout = QVBoxLayout(w); layout.setContentsMargins(16, 16, 16, 16); layout.setSpacing(18)
        
        header_box = QVBoxLayout(); header_box.setSpacing(4)
        title = QLabel("CopynDown - © 2027 DanMixerBR"); title.setStyleSheet("font-size: 16px; font-weight: 700;")
        version = QLabel(f"Version {self.main_app.version}"); version.setObjectName("muted")
        header_box.addWidget(title); header_box.addWidget(version)
        layout.addLayout(header_box)
        
        desc = QLabel("A modern, fast, and cross-platform media downloader and converter.\n\nSupported platforms: YouTube, Vimeo, Dailymotion, Twitch, Instagram, TikTok, Kwai,\nFacebook, Twitter/X, Reddit, SoundCloud, LinkedIn, Pinterest, Snapchat, Bilibili, Rumble,\nBandcamp, Mixcloud, Kick, Odysee and Globo.")
        desc.setWordWrap(True); layout.addWidget(desc)
        
        credits = QLabel("Credits & License"); credits.setObjectName("sectionTitle"); layout.addWidget(credits)
        built = QLabel("Built with:\n\n• Python    • PySide6    • yt-dlp    • FFmpeg    • Deno\n\nThis software is distributed under the MIT License.")
        built.setWordWrap(True); layout.addWidget(built)
        
        bottom = QHBoxLayout()
        github = QPushButton(" GitHub"); github.setFixedWidth(120); github.setObjectName("")
        self.main_app.set_button_icon(github, "github")
        github.clicked.connect(lambda: webbrowser.open_new("https://github.com/DanMixerBR/CopynDown"))
        
        btn_state = not (self.main_app.is_busy or self.main_app.is_updating)
        self.update_btn = QPushButton("Check for updates"); self.update_btn.setObjectName("primaryButton"); self.update_btn.setFixedWidth(140); self.update_btn.setEnabled(btn_state)
        
        def do_check():
            self.update_btn.setEnabled(False)
            self.update_btn.setText("Checking...")
            self.main_app.start_github_update(self.update_btn, self, is_startup=False, check_ytdlp_after=True)
            
        self.update_btn.clicked.connect(do_check)
        
        bottom.addWidget(github); bottom.addWidget(self.update_btn); bottom.addStretch(1)
        layout.addLayout(bottom); layout.addStretch(1)
        
        return w

    def _general_tab(self):
        w = QWidget(); layout = QVBoxLayout(w); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(12)
        layout.addWidget(self._section("General Options"))
        
        self.cb_auto = QCheckBox("Auto-paste URLs")
        self.cb_auto.setChecked(self.cfg["General"].get("auto_paste", True))
        layout.addWidget(self.cb_auto)

        self.cb_prefer = QCheckBox("Prefer video over playlist (If URL contains both)")
        self.cb_prefer.setChecked(self.cfg["General"].get("prefer_video", False))
        layout.addWidget(self.cb_prefer)
        self.cb_notify = QCheckBox("Enable desktop notifications")
        self.cb_notify.setChecked(self.cfg["General"].get("notifications", True))
        layout.addWidget(self.cb_notify)
        self.cb_updates_startup = QCheckBox("Check for updates on startup")
        self.cb_updates_startup.setChecked(self.cfg["General"].get("check_updates_startup", True))
        layout.addWidget(self.cb_updates_startup)

        self.cb_debug_mode = QCheckBox("Debug mode")
        self.cb_debug_mode.setChecked(self.cfg["General"].get("debug_mode", False))
        layout.addWidget(self.cb_debug_mode)
        
        layout.addSpacing(10)
        theme_row = QHBoxLayout(); theme_row.addWidget(QLabel("Theme:"))
        self.theme_combo = QComboBox(); self.theme_combo.addItems(["Dark", "Light"]); self.theme_combo.setFixedWidth(120)
        self.theme_combo.setCurrentText(CURRENT_THEME.capitalize()); theme_row.addWidget(self.theme_combo); theme_row.addStretch(1); layout.addLayout(theme_row)
        
        layout.addSpacing(10); layout.addWidget(self._section("Outputs"))
        self.vid_path = self._path_row(layout, "Video output folder:", self.cfg["General"].get("video_path", "~/Videos/CopynDown"), True)
        self.aud_path = self._path_row(layout, "Audio output folder:", self.cfg["General"].get("audio_path", "~/Music/CopynDown"), True)
        
        row = QHBoxLayout(); row.addWidget(QLabel("Filename template:"))
        self.tmpl_combo = QComboBox(); self.tmpl_combo.addItems(["Title (Default)", "Title + Video ID", "Title + Format ID", "Title + Resolution"]); self.tmpl_combo.setFixedWidth(180)
        self.tmpl_combo.setCurrentText(self.cfg["General"].get("file_template", "Title (Default)")); row.addWidget(self.tmpl_combo); row.addStretch(1); layout.addLayout(row)

        layout.addStretch(1); return w

    def _media_tab(self):
        w = QWidget(); layout = QVBoxLayout(w); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)
        layout.addWidget(self._section("Embed thumbnail (Cover art)"))
        layout.addSpacing(12)

        thumb_row = QHBoxLayout()
        thumb_row.setSpacing(18)

        self.cb_vid_thumb = QCheckBox("Video")
        self.cb_vid_thumb.setChecked(
            self.cfg[self.main_app.TAB_VID].get("thumb", True)
        )

        self.cb_aud_thumb = QCheckBox("Audio")
        self.cb_aud_thumb.setChecked(
            self.cfg[self.main_app.TAB_AUD].get("thumb", True)
        )

        thumb_row.addWidget(self.cb_vid_thumb)
        thumb_row.addWidget(self.cb_aud_thumb)
        thumb_row.addStretch(1)

        layout.addLayout(thumb_row)

        layout.addSpacing(24)
        layout.addWidget(self._section("Embed metadata (Artist, Title, etc)"))
        layout.addSpacing(12)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(18)

        self.cb_vid_meta = QCheckBox("Video")
        self.cb_vid_meta.setChecked(
            self.cfg[self.main_app.TAB_VID].get("meta", False)
        )

        self.cb_aud_meta = QCheckBox("Audio")
        self.cb_aud_meta.setChecked(
            self.cfg[self.main_app.TAB_AUD].get("meta", True)
        )

        meta_row.addWidget(self.cb_vid_meta)
        meta_row.addWidget(self.cb_aud_meta)
        meta_row.addStretch(1)

        layout.addLayout(meta_row)

        layout.addSpacing(24)
        layout.addWidget(self._section("Subtitles"))
        layout.addSpacing(12)

        self.cb_subs = QCheckBox("Always download subtitles")
        self.cb_subs.setChecked(
            self.cfg[self.main_app.TAB_VID].get("native_subs", False) or
            self.cfg[self.main_app.TAB_VID].get("auto_subs", False)
        )

        self.cb_embed = QCheckBox("Always embed subtitles")
        self.cb_embed.setChecked(self.cfg[self.main_app.TAB_VID].get("embed_subs", False))

        def update_subs():
            self.cb_embed.setEnabled(self.cb_subs.isChecked())
            if not self.cb_embed.isEnabled():
                self.cb_embed.setChecked(False)

        self.cb_subs.stateChanged.connect(update_subs)
        update_subs()

        layout.addWidget(self.cb_subs)
        layout.addSpacing(8)
        layout.addWidget(self.cb_embed)
        
        lang_map = self.main_app.lang_map
        self.rev_map = self.main_app.rev_lang_map
        
        layout.addSpacing(20); lang_row = QHBoxLayout(); lang_row.setSpacing(8)
        lang_col = QVBoxLayout(); lang_col.addWidget(QLabel("Language:"))
        self.lang_combo = QComboBox(); self.lang_combo.addItems(list(lang_map.values())[1:]); self.lang_combo.setFixedWidth(140); self.lang_combo.setCurrentText(lang_map.get(self.cfg[self.main_app.TAB_VID].get("langs", "en"), "English"))
        lang_col.addWidget(self.lang_combo); lang_row.addLayout(lang_col)
        
        trans_col = QVBoxLayout(); trans_col.addWidget(QLabel("Translate to:"))
        self.trans_combo = QComboBox(); self.trans_combo.addItems(list(lang_map.values())); self.trans_combo.setFixedWidth(140); self.trans_combo.setCurrentText(lang_map.get(self.cfg[self.main_app.TAB_VID].get("trans_langs", "none"), "None"))
        trans_col.addWidget(self.trans_combo); lang_row.addLayout(trans_col); lang_row.addStretch(1)
        
        layout.addLayout(lang_row); layout.addStretch(1); return w

    def _conversion_tab(self):
        w = QWidget(); layout = QVBoxLayout(w); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)
        layout.addWidget(self._section("Conversion Profile")); layout.addSpacing(12)
        
        self.prof_combo = QComboBox(); self.prof_combo.addItems(["High Quality", "Balanced", "Economy"])
        self.prof_combo.setFixedWidth(140); self.prof_combo.setCurrentText(self.cfg["General"].get("conv_profile", "High Quality"))
        layout.addWidget(self.prof_combo, 0, Qt.AlignmentFlag.AlignLeft)
        
        layout.addSpacing(14)
        legend = QLabel("• High Quality: Visually lossless. Ideal for archiving, but generates\n  larger files.\n\n• Balanced: The sweet spot. Excellent quality with optimized file size.\n\n• Economy: Maximum compression. Generates the smallest files while\n  keeping good quality."); legend.setObjectName("muted"); legend.setWordWrap(True)
        layout.addWidget(legend)

        layout.addSpacing(20)
        
        c_box = QFrame(); c_box.setStyleSheet(f"QFrame {{ background-color: {COLORS['card']}; border-radius: 10px; }}")
        c_lay = QVBoxLayout(c_box); c_lay.setContentsMargins(0, 10, 15, 15); c_lay.setSpacing(10)
        
        self.cb_custom = Switch("Enable custom profile")
        self.cb_custom.setChecked(self.cfg["General"].get("custom_profile", False))
        c_lay.addWidget(self.cb_custom); c_lay.addSpacing(5)
        
        grid = QGridLayout(); grid.setContentsMargins(0, 0, 0, 0); grid.setHorizontalSpacing(15); grid.setVerticalSpacing(10)
        
        grid.setColumnStretch(2, 1)
        
        grid.addWidget(QLabel("CRF Value (0-51):"), 0, 0)
        self.crf_entry = QLineEdit(self.cfg["General"].get("custom_crf", "18")); self.crf_entry.setFixedWidth(60)
        grid.addWidget(self.crf_entry, 0, 1, Qt.AlignmentFlag.AlignLeft)
        
        grid.addWidget(QLabel("Preset (H.264/H.265):"), 1, 0)
        self.preset_combo = QComboBox(); self.preset_combo.addItems(["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"])
        self.preset_combo.setCurrentText(self.cfg["General"].get("custom_preset", "faster"))
        grid.addWidget(self.preset_combo, 1, 1)
        
        grid.addWidget(QLabel("CPU-Used (VP9):"), 2, 0)
        self.cpu_combo = QComboBox(); self.cpu_combo.addItems(["0", "1", "2", "3", "4", "5"])
        self.cpu_combo.setCurrentText(self.cfg["General"].get("custom_cpu_used", "4"))
        grid.addWidget(self.cpu_combo, 2, 1)
        
        c_lay.addLayout(grid)
        layout.addWidget(c_box)

        def toggle_custom_profile():
            is_custom = self.cb_custom.isChecked()
            self.prof_combo.setEnabled(not is_custom) 
            self.crf_entry.setEnabled(is_custom)      
            self.preset_combo.setEnabled(is_custom)   
            self.cpu_combo.setEnabled(is_custom)      
            
        self.cb_custom.toggled.connect(toggle_custom_profile)
        toggle_custom_profile()
        
        layout.addStretch(1); return w

    def _network_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._section("Network Options"))
        layout.addSpacing(12)

        self.cb_proxy = Switch("Use Proxy Server")
        self.cb_proxy.setChecked(self.cfg["General"].get("use_proxy", False))
        layout.addWidget(self.cb_proxy)

        layout.addSpacing(10)

        self.proxy_entry = QLineEdit(self.cfg["General"].get("proxy_url", ""))
        self.proxy_entry.setPlaceholderText("http://ip:port or socks5://ip:port")
        self.proxy_entry.setFixedWidth(350)
        self.proxy_entry.setEnabled(self.cb_proxy.isChecked())
        self.cb_proxy.toggled.connect(self.proxy_entry.setEnabled)
        layout.addWidget(self.proxy_entry)

        layout.addSpacing(12)

        net_grid = QGridLayout()
        net_grid.setContentsMargins(0, 0, 0, 0)
        net_grid.setHorizontalSpacing(10)
        net_grid.setVerticalSpacing(10)
        net_grid.setColumnStretch(2, 1)

        net_grid.addWidget(QLabel("Speed limit:"), 0, 0)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["Unlimited", "1 MB/s", "5 MB/s", "10 MB/s", "25 MB/s", "50 MB/s"])
        self.speed_combo.setFixedWidth(140)
        self.speed_combo.setCurrentText(self.cfg["General"].get("speed_limit", "Unlimited"))
        net_grid.addWidget(self.speed_combo, 0, 1)

        net_grid.addWidget(QLabel("Concurrent fragments:"), 1, 0)
        self.frag_combo = QComboBox()
        self.frag_combo.addItems(["1 (Default)", "2", "4", "8"])
        self.frag_combo.setFixedWidth(140)
        saved_frag = str(self.cfg["General"].get("concurrent_fragments", "1 (Default)"))
        self.frag_combo.setCurrentText("1 (Default)" if saved_frag == "1" else saved_frag)
        net_grid.addWidget(self.frag_combo, 1, 1)

        net_grid.addWidget(QLabel("Max retries:"), 2, 0)
        self.retries = QLineEdit(self.cfg["General"].get("max_retries", "10"))
        self.retries.setFixedWidth(40)
        net_grid.addWidget(self.retries, 2, 1)

        layout.addLayout(net_grid)

        layout.addSpacing(24)
        layout.addWidget(self._section("Delay"))
        layout.addSpacing(12)

        row2 = QHBoxLayout()
        row2.setSpacing(10)
        row2.addWidget(QLabel("Delay mode:"))
        self.delay = QComboBox()
        self.delay.addItems(["None", "Playlist Only", "All Downloads"])
        self.delay.setFixedWidth(140)
        self.delay.setCurrentText(self.cfg["General"].get("delay_mode", "Playlist Only"))
        row2.addWidget(self.delay)
        row2.addStretch(1)
        layout.addLayout(row2)

        layout.addSpacing(10)

        row3 = QHBoxLayout()
        row3.setSpacing(6)
        row3.addWidget(QLabel("Sleep intervals (Sec):  Min"))
        self.s_min = QLineEdit(self.cfg["General"].get("sleep_min", "5"))
        self.s_min.setFixedWidth(40)
        row3.addWidget(self.s_min)
        row3.addWidget(QLabel("Max"))
        self.s_max = QLineEdit(self.cfg["General"].get("sleep_max", "10"))
        self.s_max.setFixedWidth(40)
        row3.addWidget(self.s_max)
        row3.addWidget(QLabel("Requests"))
        self.s_req = QLineEdit(self.cfg["General"].get("sleep_req", "1"))
        self.s_req.setFixedWidth(40)
        row3.addWidget(self.s_req)
        row3.addStretch(1)
        layout.addLayout(row3)

        layout.addSpacing(10)

        c_box = QFrame()
        c_box.setObjectName("cookieBox")
        c_box.setStyleSheet(f"QFrame#cookieBox {{ background-color: {COLORS['card']}; border-radius: 10px; }}")
        c_lay = QVBoxLayout(c_box)
        c_lay.setContentsMargins(0, 10, 15, 10)
        c_lay.setSpacing(12)
        c_lay.addWidget(self._section("Cookies"))
        self.cb_cookies = Switch("Use cookies file")
        self.cb_cookies.setChecked(self.cfg["General"].get("use_cookies", True))
        c_lay.addWidget(self.cb_cookies)
        c_lay.addSpacing(8)
        r_row = QHBoxLayout()
        self.r_auto = QRadioButton("Auto-extract (Edge/Firefox/Brave)")
        self.r_txt = QRadioButton("Import from text file")
        r_row.addWidget(self.r_auto)
        r_row.addSpacing(10)
        r_row.addWidget(self.r_txt)
        r_row.addStretch(1)
        c_lay.addLayout(r_row)

        stack = QStackedWidget()
        p_auto = QWidget()
        p_auto_lay = QVBoxLayout(p_auto)
        p_auto_lay.setContentsMargins(0, 2, 0, 0)
        p_auto_lay.setSpacing(8)
        n_auto = QLabel("Note: May require closing the browser or running the app as Administrator.")
        n_auto.setObjectName("muted")
        p_auto_lay.addWidget(n_auto)
        row_ext = QHBoxLayout()
        self.browser_combo = QComboBox()
        self.browser_combo.addItems(["Edge", "Firefox", "Brave", "Safari"])
        self.browser_combo.setFixedWidth(120)
        saved_browser = self.cfg["General"].get("cookie_browser", "Edge")
        if saved_browser in ["Edge", "Firefox", "Brave", "Safari"]:
            self.browser_combo.setCurrentText(saved_browser)

        btn_ext = QPushButton("Extract cookies")
        btn_ext.setObjectName("primaryButton")
        btn_ext.setFixedWidth(120)
        row_ext.addWidget(self.browser_combo)
        row_ext.addWidget(btn_ext)
        row_ext.addStretch(1)
        p_auto_lay.addLayout(row_ext)

        def perform_extraction():
            btn_ext.setEnabled(False); btn_ext.setText("Extracting...")
            browser = self.browser_combo.currentText().lower()
            raw_c_path = self.cookie_path.text().strip() or self.main_app.cookies_path_default
            c_path = os.path.expanduser(raw_c_path)
            if not os.path.isabs(c_path):
                c_path = os.path.join(base_dir, c_path)
            c_path = c_path.replace("\\", "/")

            def reset_btn():
                try:
                    btn_ext.setEnabled(True)
                    btn_ext.setText("Extract cookies")
                    btn_ext.setIcon(QIcon())
                    btn_ext.setStyleSheet("")
                except RuntimeError:
                    pass

            def thread_task():
                try:
                    import rookiepy
                    self.main_app.safe_ui(self.main_app.add_to_log, f">>> Bypassing browser locks and extracting {browser.capitalize()} cookies...")
                    browsers = {"edge": getattr(rookiepy, 'edge', None), "firefox": getattr(rookiepy, 'firefox', None), "brave": getattr(rookiepy, 'brave', None), "safari": getattr(rookiepy, 'safari', None)}
                    if browser not in browsers or browsers[browser] is None: raise ValueError(f"The browser '{browser.capitalize()}' is not supported on your OS.")
                    
                    ext_args = {"domains": self.main_app.valid_domains}
                    extracted_cookies = None
                    if browser == "firefox" and not self.main_app.is_windows:
                        linux_dir = os.path.expanduser("~/.config/mozilla/firefox/")
                        if os.path.exists(linux_dir):
                            newest_db = None; newest_time = 0
                            for folder_name in os.listdir(linux_dir):
                                potential_db = os.path.join(linux_dir, folder_name, "cookies.sqlite")
                                if os.path.isfile(potential_db):
                                    mod_time = os.path.getmtime(potential_db)
                                    if mod_time > newest_time: newest_time = mod_time; newest_db = potential_db
                            if newest_db:
                                self.main_app.safe_ui(self.main_app.add_to_log, ">>> Linux custom path detected! Injecting database...")
                                extracted_cookies = rookiepy.firefox_based(db_path=newest_db, domains=self.main_app.valid_domains)
                    
                    if extracted_cookies is None: extracted_cookies = browsers[browser](**ext_args)
                    if not extracted_cookies: raise Exception("No cookies found for the target domains. Are you logged in?")

                    parent_dir = os.path.dirname(c_path)
                    if parent_dir and not os.path.exists(parent_dir):
                        os.makedirs(parent_dir, exist_ok=True)

                    with open(c_path, 'w', encoding='utf-8') as f:
                        f.write("# Netscape HTTP Cookie File\n# Generated by CopynDown Native Extractor\n\n")
                        for c in extracted_cookies:
                            domain = c.get('domain', '')
                            include_sub = 'TRUE' if domain.startswith('.') else 'FALSE'
                            path = c.get('path', '/')
                            secure = 'TRUE' if c.get('secure') else 'FALSE'
                            expires = str(int(c.get('expires', 0))) if c.get('expires') else '0'
                            name = c.get('name', '')
                            value = c.get('value', '')
                            f.write(f"{domain}\t{include_sub}\t{path}\t{secure}\t{expires}\t{name}\t{value}\n")
                    
                    self.main_app.safe_ui(lambda: (
                        btn_ext.setText(" Success!"),
                        self.main_app.set_button_icon(btn_ext, "success"),
                        btn_ext.setStyleSheet(f"background-color: {COLORS['success']}; color: white; border: none;")
                    ))
                    self.main_app.safe_ui(self.main_app.add_to_log, f">>> Successfully generated valid cookies.txt at {c_path}")
                    self.main_app.safe_ui(lambda: QTimer.singleShot(3000, reset_btn))

                except Exception as e:
                    err_msg = str(e)
                    self.main_app.safe_ui(lambda: (
                        btn_ext.setText(" Error"),
                        self.main_app.set_button_icon(btn_ext, "error"),
                        btn_ext.setStyleSheet(f"background-color: {COLORS['danger']}; color: white; border: none;")
                    ))
                    self.main_app.safe_ui(lambda m=err_msg: QMessageBox.critical(self.main_app, "Extraction Error", f"Failed to extract cookies.\n\nDetails: {m}"))
                    self.main_app.safe_ui(self.main_app.add_to_log, f">>> Cookie extraction error: {err_msg}")
                    self.main_app.safe_ui(lambda: QTimer.singleShot(3000, reset_btn))

            threading.Thread(target=thread_task, daemon=True).start()

        btn_ext.clicked.connect(perform_extraction)
        
        p_txt = QWidget(); p_txt_lay = QVBoxLayout(p_txt); p_txt_lay.setContentsMargins(0, 2, 0, 0); p_txt_lay.setSpacing(8)
        n_txt = QLabel("1. Install 'Get cookies.txt LOCALLY' extension in your browser.\n2. Export the file and select it below:"); n_txt.setObjectName("muted"); p_txt_lay.addWidget(n_txt)
        self.cookie_path = self._path_row(p_txt_lay, "", self.cfg["General"].get("cookies_path", "bin/cookies.txt"), False, True)
        
        stack.addWidget(p_auto); stack.addWidget(p_txt); c_lay.addWidget(stack)
        self.r_auto.toggled.connect(lambda c: stack.setCurrentIndex(0) if c else None)
        self.r_txt.toggled.connect(lambda c: stack.setCurrentIndex(1) if c else None)
        if self.cfg["General"].get("cookie_mode", "auto") == "file":
            self.r_txt.setChecked(True)
        else:
            self.r_auto.setChecked(True)
        layout.addWidget(c_box)
        layout.addStretch(1)
        return w

    def _section(self, text):
        lbl = QLabel(text); lbl.setObjectName("sectionTitle"); return lbl

    def _path_row(self, parent_layout, label_text, path, is_dir, has_ext=False):
        if label_text: parent_layout.addWidget(QLabel(label_text)); parent_layout.addSpacing(-8)
        row = QHBoxLayout()
        edit = QLineEdit(format_display_path(path))
        edit.setReadOnly(True)
        edit.setFixedWidth(350)
        btn = QPushButton("Browse"); btn.setObjectName("browseButton"); btn.setFixedWidth(75)
        
        def do_browse():
            title = "Select Output Folder" if is_dir else "Select Cookies File"
            start_path = format_display_path(edit.text() or "~")
            if not is_dir:
                start_path = os.path.dirname(start_path)

            p = (
                QFileDialog.getExistingDirectory(self, title, start_path)
                if is_dir
                else QFileDialog.getOpenFileName(self, title, start_path, "Text Files (*.txt)")[0]
            )
            if p:
                edit.setText(format_display_path(p))

        btn.clicked.connect(do_browse)
        row.addWidget(edit); row.addWidget(btn)
        
        if has_ext:
            btn_ext = QPushButton("Get extension"); btn_ext.setObjectName("primaryButton"); btn_ext.setFixedWidth(120)
            btn_ext.clicked.connect(lambda: webbrowser.open_new("https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc"))
            row.addWidget(btn_ext)
            
        row.addStretch(1)
        parent_layout.addLayout(row)
        return edit

    def restore_defaults(self):
        self.vid_path.setText(format_display_path("~/Videos/CopynDown"))
        self.aud_path.setText(format_display_path("~/Music/CopynDown"))
        self.cookie_path.setText(format_display_path("bin/cookies.txt"))
        self.cb_cookies.setChecked(True)
        self.browser_combo.setCurrentText("Edge")
        self.r_auto.setChecked(True)
        self.theme_combo.setCurrentText("Dark")
        self.cb_auto.setChecked(True); self.cb_prefer.setChecked(False)
        self.cb_updates_startup.setChecked(True)
        self.cb_debug_mode.setChecked(False)
        self.cb_notify.setChecked(True)
        self.cb_vid_thumb.setChecked(True)
        self.cb_aud_thumb.setChecked(True)
        self.cb_vid_meta.setChecked(False)
        self.cb_aud_meta.setChecked(True)
        self.cb_subs.setChecked(False)
        self.cb_embed.setChecked(False)
        self.lang_combo.setCurrentText("English"); self.trans_combo.setCurrentText("None")
        self.prof_combo.setCurrentText("High Quality"); self.tmpl_combo.setCurrentText("Title (Default)")
        self.delay.setCurrentText("Playlist Only")
        self.retries.setText("10"); self.s_min.setText("5"); self.s_max.setText("10"); self.s_req.setText("1")
        self.speed_combo.setCurrentText("Unlimited")
        self.frag_combo.setCurrentText("1 (Default)")
        self.cb_proxy.setChecked(False); self.proxy_entry.setText("")
        self.cb_custom.setChecked(False)
        self.crf_entry.setText("18")
        self.preset_combo.setCurrentText("faster")
        self.cpu_combo.setCurrentText("4")

    def save_settings(self):
        global CURRENT_THEME, COLORS
        sel_theme = self.theme_combo.currentText().lower()
        crf_val = self.crf_entry.text().strip()
        if not crf_val.isdigit() or not (0 <= int(crf_val) <= 51):
            crf_val = "18"

        self.cfg["General"].update({
            "video_path": self.vid_path.text(), "audio_path": self.aud_path.text(), "auto_paste": self.cb_auto.isChecked(),
            "use_cookies": self.cb_cookies.isChecked(), "cookies_path": self.cookie_path.text(),
            "cookie_mode": "file" if self.r_txt.isChecked() else "auto",
            "cookie_browser": self.browser_combo.currentText(),
            "prefer_video": self.cb_prefer.isChecked(), "check_updates_startup": self.cb_updates_startup.isChecked(),
            "debug_mode": self.cb_debug_mode.isChecked(),
            "notifications": self.cb_notify.isChecked(),
            "max_retries": self.retries.text(), "file_template": self.tmpl_combo.currentText(),
            "delay_mode": self.delay.currentText(), "sleep_min": self.s_min.text(), "sleep_max": self.s_max.text(), "sleep_req": self.s_req.text(),
            "conv_profile": self.prof_combo.currentText(),
            "speed_limit": self.speed_combo.currentText(),
            "concurrent_fragments": self.frag_combo.currentText().split()[0],
            "use_proxy": self.cb_proxy.isChecked(),
            "proxy_url": self.proxy_entry.text(),
            "theme": sel_theme,
            "custom_profile": self.cb_custom.isChecked(),
            "custom_crf": crf_val,
            "custom_preset": self.preset_combo.currentText(),
            "custom_cpu_used": self.cpu_combo.currentText()
        })
        self.cfg[self.main_app.TAB_VID].update({
            "thumb": self.cb_vid_thumb.isChecked(),
            "meta": self.cb_vid_meta.isChecked(),
            "native_subs": self.cb_subs.isChecked(),
            "auto_subs": self.cb_subs.isChecked(),
            "embed_subs": self.cb_embed.isChecked(),
            "langs": self.rev_map.get(self.lang_combo.currentText(), "en"),
            "trans_langs": self.rev_map.get(self.trans_combo.currentText(), "none")
        })

        self.cfg[self.main_app.TAB_AUD].update({
            "thumb": self.cb_aud_thumb.isChecked(),
            "meta": self.cb_aud_meta.isChecked()
        })
        
        if sel_theme != CURRENT_THEME:
            CURRENT_THEME = sel_theme; COLORS = THEMES[CURRENT_THEME]
            QApplication.instance().setStyleSheet(get_app_qss())
            
            apply_theme_titlebar(self.main_app)
            apply_theme_titlebar(self)
                
            if getattr(self.main_app, 'log_window', None):
                apply_theme_titlebar(self.main_app.log_window)
            
            self.main_app.refresh_theme_colors()
            
        self.main_app.save_config()
        self.main_app.update_folder_context()
        self.main_app.subs_embed_check.setChecked(self.cb_embed.isChecked())
        self.main_app.subs_lang_combo.setCurrentText(self.lang_combo.currentText())
        self.main_app.subs_trans_combo.setCurrentText(self.trans_combo.currentText())
        self.main_app.switch_subtitles.setChecked(self.cb_subs.isChecked())
        self.main_app.evaluate_ui_state()
        self.accept()
        self.main_app.add_to_log(">>> Settings saved successfully.")
        
class CopynDownApp(QMainWindow):
    ui_signal = Signal(object, tuple, dict)
    def __init__(self):
        super().__init__()
        self.ui_signal.connect(self._execute_safe_ui)
        self.TAB_VID = "Save Video"; self.TAB_AUD = "Save Audio"; self.TAB_C_VID = "Convert Video"; self.TAB_C_AUD = "Convert Audio"
        self.tabs = [self.TAB_VID, self.TAB_AUD, self.TAB_C_VID, self.TAB_C_AUD]
        
        self.is_windows = os.name == 'nt'; self.exe = ".exe" if self.is_windows else ""
        self.config_file = os.path.join(bin_path, "config.txt").replace("\\", "/")
        self.ytdlp_path = os.path.join(bin_path, f"yt-dlp{self.exe}").replace("\\", "/")
        self.cookies_path_default = os.path.join(bin_path, "cookies.txt").replace("\\", "/")
        self.version_file = os.path.join(bin_path, "version.txt").replace("\\", "/")
        
        self.version = self.get_local_version()

        self.setWindowTitle("CopynDown")
        self.resize(850, 650); self.setMinimumSize(850, 650)

        self.status_timer = QTimer(self); self.status_timer.setSingleShot(True); self.status_timer.timeout.connect(self.reset_status)
        self.ui_update_timer = QTimer(self); self.ui_update_timer.setSingleShot(True); self.ui_update_timer.timeout.connect(self.evaluate_ui_state)

        self.log_window = None
        self.current_process = None; self.current_playlist_item = ""
        self.is_cancelling = False; self.is_busy = False; self.is_updating = False
        self.download_queue = []; self.is_queue_running = False
        
        self.title_fetch_semaphore = threading.Semaphore(1)
        self.queue_generation = 0
        self.queue_update_timer = QTimer(self)
        self.queue_update_timer.setSingleShot(True)
        self.queue_update_timer.timeout.connect(self._do_update_queue_ui)
        
        self.history_timer = QTimer(self)
        self.history_timer.setSingleShot(True)
        self.history_timer.timeout.connect(self._do_save_history)

        self.re_progress = re.compile(
            r'(\d+(?:\.\d+)?)%'
            r'(?:\s+of\s+~?\s*([\d.]+)\s*([KMGTP]?i?B))?'
            r'(?:\s+at\s+(Unknown|\d+(?:\.\d+)?)\s*([KMGTP]?i?B/s))?'
            r'(?:\s+ETA\s+(Unknown|[\d:]+))?'
        )
        self.valid_domains = [
            "youtube.com", "youtu.be", "instagram.com", "tiktok.com", "twitter.com", 
            "//x.com", ".x.com", "facebook.com", "fb.watch", "twitch.tv", "clips.twitch.tv", 
            "vimeo.com", "reddit.com", "dailymotion.com", "dai.ly", "soundcloud.com",
            "linkedin.com", "pinterest.com", "snapchat.com", "bilibili.com", 
            "rumble.com", "bandcamp.com", "mixcloud.com", "kick.com", "odysee.com",
            "kwai.com", "kw.ai", "globo.com"
        ]
        self.social_domains = (
            "instagram.com", "tiktok.com", "kwai.com", "kw.ai", "twitter.com",
            "//x.com", ".x.com", "facebook.com", "fb.watch", "reddit.com", 
            "linkedin.com", "pinterest.com", "snapchat.com"
            )
        self.full_logs_list = ["--- Program Logs ---"]

        self.config_data = {
            "General": { 
                "auto_paste": True, "use_cookies": True, "cookies_path": format_display_path(self.cookies_path_default),
                "cookie_mode": "auto", "cookie_browser": "Edge",
                "video_path": format_display_path("~/Videos/CopynDown"), "audio_path": format_display_path("~/Music/CopynDown"),
                "prefer_video": False, "check_updates_startup": True, "debug_mode": False, "notifications": True,
                "max_retries": "10", "file_template": "Title (Default)", "delay_mode": "Playlist Only", 
                "sleep_min": "5", "sleep_max": "10", "sleep_req": "1", "conv_profile": "High Quality",
                "custom_profile": False, "custom_crf": "18", "custom_preset": "faster", "custom_cpu_used": "4",
                "speed_limit": "Unlimited", "concurrent_fragments": "1 (Default)", "use_proxy": False, "proxy_url": ""                
            },
            self.TAB_VID: {"thumb": True, "meta": False, "native_subs": False, "auto_subs": False, "embed_subs": False, "langs": "en", "trans_langs": "none"},
            self.TAB_AUD: {"thumb": True, "meta": True}
        }
        self.load_config()
        for k in ("video_path", "audio_path", "cookies_path"):
            if self.config_data["General"].get(k):
                self.config_data["General"][k] = format_display_path(self.config_data["General"][k])

        self.lang_map = {
            "none": "None", "zh-Hans": "Chinese (S)", "zh-Hant": "Chinese (T)", "nl": "Dutch",
            "en": "English", "fr": "French", "de": "German", "id": "Indonesian",
            "it": "Italian", "ja": "Japanese", "ko": "Korean", "pl": "Polish",
            "pt": "Portuguese", "ru": "Russian", "es": "Spanish", "th": "Thai",
            "tr": "Turkish", "vi": "Vietnamese"
        }
        self.rev_lang_map = {v: k for k, v in self.lang_map.items()}
        self.lang_variants = {
            "zh-Hans": ["zh-Hans"], "zh-Hant": ["zh-Hant"], "nl": ["nl", "nl-NL"],
            "en": ["en", "en-US", "en-GB"], "fr": ["fr", "fr-FR", "fr-CA"], "de": ["de", "de-DE"],
            "id": ["id", "id-ID"], "it": ["it", "it-IT"], "ja": ["ja", "ja-JP"],
            "ko": ["ko", "ko-KR"], "pl": ["pl", "pl-PL"], "pt": ["pt", "pt-BR", "pt-PT"],
            "ru": ["ru", "ru-RU"], "es": ["es", "es-ES", "es-419"], "th": ["th", "th-TH"],
            "tr": ["tr", "tr-TR"], "vi": ["vi", "vi-VN"]
        }

        self.last_folder = self.config_data["General"]["video_path"]
        self.current_category = self.TAB_VID
        self.init_notifications()
        
        global CURRENT_THEME, COLORS
        saved_theme = self.config_data.get("General", {}).get("theme", "dark")
        if saved_theme in THEMES:
            CURRENT_THEME = saved_theme
            COLORS = THEMES[CURRENT_THEME]
        QApplication.instance().setStyleSheet(get_app_qss())

        self.startupinfo = None
        if self.is_windows:
            self.startupinfo = subprocess.STARTUPINFO()
            self.startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            self.startupinfo.wShowWindow = subprocess.SW_HIDE
        
        self.history_file = os.path.join(bin_path, "history.txt").replace("\\", "/")
        self.load_history()
        self._build_ui()
        self.select_tab(self.TAB_VID)
        apply_theme_titlebar(self)
        center_window(self)

        if self.config_data["General"].get("check_updates_startup", True):
            QTimer.singleShot(500, lambda: self.start_github_update(is_startup=True))

    def init_notifications(self):
        self.tray_icon = None
        if not QSystemTrayIcon.isSystemTrayAvailable(): return
        icon = QApplication.windowIcon()
        if icon.isNull():
            for icon_name in ("icon.ico", "icon.png", "logo.png"):
                icon_path = os.path.join(bin_path, "icons", icon_name).replace("\\", "/")
                if os.path.exists(icon_path):
                    icon = QIcon(icon_path)
                    break
        if icon.isNull(): return
        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip("CopynDown")
        self.tray_icon.show()
        self.tray_icon.messageClicked.connect(self.restore_from_notification)
        self.tray_icon.activated.connect(self.restore_from_tray_icon)

    def notify_user(self, title, message, icon_type=None):
        if not self.config_data.get("General", {}).get("notifications", True): return
        if not getattr(self, "tray_icon", None): return
        if icon_type is None: icon_type = QSystemTrayIcon.MessageIcon.Information
        self.tray_icon.showMessage(title, message, icon_type, 5000)    
    
    def restore_from_notification(self):
        self.showNormal(); self.raise_(); self.activateWindow()

    def restore_from_tray_icon(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore_from_notification()
    
    def changeEvent(self, event):
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.on_clipboard_change()
        super().changeEvent(event)
        
    def _set_action_icon(self, btn, icon_name, fallback_text):
        btn.setProperty("icon_name", icon_name)
        btn.setProperty("fallback_text", fallback_text)
        icon_path = os.path.join(bin_path, "icons", CURRENT_THEME, f"{icon_name}.svg").replace("\\", "/")
        if os.path.exists(icon_path):
            from PySide6.QtCore import QSize
            btn.setText("")
            btn.setIcon(QIcon(icon_path))
            btn.setIconSize(QSize(15, 15))
        else:
            btn.setIcon(QIcon())
            btn.setText(fallback_text)

    def select_queue_card(self, index):
        if index is not None and 0 <= index < len(self.download_queue):
            self.selected_task = self.download_queue[index]
        else:
            self.selected_task = None

        if hasattr(self, "queue_rows"):
            for i, row in enumerate(self.queue_rows):
                if i < len(self.download_queue) and row["frame"].isVisible():
                    is_sel = (self.download_queue[i] is self.selected_task)
                    border = f"1px solid {COLORS['blue']}" if is_sel else "1px solid transparent"
                    row["frame"].setStyleSheet(
                        f"QFrame#queueCard {{ background-color: {COLORS['input']}; border: {border}; border-radius: 8px; }}"
                    )

    def _create_queue_row(self):
        f = QFrame()
        f.setObjectName("queueCard")
        f.setMinimumHeight(75)
        f.setStyleSheet(
            f"QFrame#queueCard {{ background-color: {COLORS['input']}; border: 1px solid transparent; border-radius: 8px; }}"
        )

        f.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        f.customContextMenuRequested.connect(lambda pos, frame=f: self._show_queue_context_menu(pos, frame))

        def on_card_press(event, frame=f):
            QFrame.mousePressEvent(frame, event)
            if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
                self.select_queue_card(frame.property("queue_index"))

        def on_card_double_click(event, frame=f):
            QFrame.mouseDoubleClickEvent(frame, event)
            if event.button() == Qt.MouseButton.LeftButton:
                idx = frame.property("queue_index")
                if idx is not None and 0 <= idx < len(self.download_queue):
                    self.select_queue_card(idx)
                    task = self.download_queue[idx]
                    resolved_file = self._resolve_task_file(task)
                    if task.get("status") == "Completed" and resolved_file:
                        self.open_specific_file(resolved_file)

        f.mousePressEvent = on_card_press
        f.mouseDoubleClickEvent = on_card_double_click

        f_lay = QHBoxLayout(f)
        f_lay.setContentsMargins(12, 12, 12, 12)

        btn_action = QPushButton()
        btn_action.setFixedSize(32, 32)
        btn_style = (f"QPushButton {{ background-color: {COLORS['button']}; color: {COLORS['text']}; border-radius: 4px; padding: 0px; font-weight: bold; font-size: 15px; }}"
                     f"QPushButton:hover {{ background-color: {COLORS['button_hover']}; }}")
        btn_action.setStyleSheet(btn_style)
        self._set_action_icon(btn_action, "play", "▶")
        btn_action.clicked.connect(lambda checked=False, btn=btn_action: self.toggle_queue_item_state(btn.property("queue_index")))

        info_lay = QVBoxLayout()
        info_lay.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        info_lay.setSpacing(6)

        name_lbl = ElidedLabel("")
        name_lbl.setMinimumWidth(50)
        name_lbl.setStyleSheet("font-weight: bold; font-size: 13px;")

        status_lbl = QLabel("")
        status_lbl.setStyleSheet("font-size: 11px; font-weight: bold;")

        item_progress = QProgressBar()
        item_progress.setRange(0, 100)
        item_progress.setValue(0)
        item_progress.setTextVisible(False)
        item_progress.setFixedHeight(4)
        item_progress.setVisible(False)
        sp = item_progress.sizePolicy(); sp.setRetainSizeWhenHidden(True); item_progress.setSizePolicy(sp)

        info_lay.addWidget(name_lbl)
        info_lay.addWidget(status_lbl)
        info_lay.addWidget(item_progress)

        btn_up = QPushButton("▲"); btn_down = QPushButton("▼"); btn_remove = QPushButton("X")
        btn_up.setFixedSize(30, 24); btn_down.setFixedSize(30, 24); btn_remove.setFixedSize(30, 24)

        btn_sub_style = (f"QPushButton {{ background-color: {COLORS['button']}; color: {COLORS['text']}; border-radius: 4px; padding: 0px; font-weight: bold; font-size: 13px; }}"
                         f"QPushButton:hover {{ background-color: {COLORS['button_hover']}; }}"
                         f"QPushButton:disabled {{ background-color: {COLORS['input2']}; color: {COLORS['muted2']}; }}")
        btn_remove_style = (f"QPushButton {{ background-color: {COLORS['button']}; color: {COLORS['text']}; border-radius: 4px; padding: 0px; font-weight: bold; font-size: 13px; }}"
                            f"QPushButton:hover {{ background-color: {COLORS['danger']}; color: white; }}"
                            f"QPushButton:disabled {{ background-color: {COLORS['input2']}; color: {COLORS['muted2']}; }}")

        btn_up.setStyleSheet(btn_sub_style); btn_down.setStyleSheet(btn_sub_style); btn_remove.setStyleSheet(btn_remove_style)

        btn_remove.clicked.connect(lambda checked=False, btn=btn_remove: self.delete_queue_item(btn.property("queue_index")))
        btn_up.clicked.connect(lambda checked=False, btn=btn_up: self.move_queue_item(btn.property("queue_index"), -1))
        btn_down.clicked.connect(lambda checked=False, btn=btn_down: self.move_queue_item(btn.property("queue_index"), 1))

        f_lay.addWidget(btn_action)
        f_lay.addLayout(info_lay, 1)
        f_lay.addWidget(btn_up); f_lay.addWidget(btn_down); f_lay.addWidget(btn_remove)

        self.history_layout.addWidget(f)

        return {"frame": f, "name": name_lbl, "status": status_lbl, "progress": item_progress, "action": btn_action, "up": btn_up, "down": btn_down, "remove": btn_remove}

    def _resolve_task_file(self, task):
        file_path = task.get("file_path", "")
        if not file_path and task.get("is_convert") and task.get("cmd"):
            file_path = task["cmd"][-1]
        if file_path:
            resolved = os.path.realpath(os.path.expanduser(file_path))
            return resolved if os.path.isfile(resolved) else ""

        # Conversões sempre têm caminho exato; nunca faz busca aproximada na pasta
        if task.get("is_convert"):
            return ""

        dest_folder = task.get("dest_folder", "")
        if task.get("status") == "Completed" and dest_folder:
            folder = os.path.realpath(os.path.expanduser(dest_folder))
            if os.path.isdir(folder):
                ignore_exts = (".srt", ".vtt", ".ass", ".lrc", ".webp", ".jpg", ".jpeg", ".png", ".part", ".ytdl", ".temp")
                norm_title = re.sub(r"[^a-z0-9]+", "", task.get("name", "").lower())
                if len(norm_title) >= 4:
                    try:
                        for fname in os.listdir(folder):
                            if fname.lower().endswith(ignore_exts):
                                continue
                            fpath = os.path.join(folder, fname)
                            if os.path.isfile(fpath):
                                norm_stem = re.sub(r"[^a-z0-9]+", "", os.path.splitext(fname)[0].lower())
                                if norm_stem == norm_title or (len(norm_stem) >= 6 and norm_title in norm_stem):
                                    resolved = os.path.realpath(fpath)
                                    task["file_path"] = resolved
                                    self.save_history()
                                    return resolved
                    except Exception:
                        pass
        return ""

    def _show_queue_context_menu(self, pos, frame):
        index = frame.property("queue_index")
        if index is not None and 0 <= index < len(self.download_queue):
            task = self.download_queue[index]
            status = task.get("status", "Pending")
            url = task.get("url", "")
            dest_folder = task.get("dest_folder", "")

            from PySide6.QtWidgets import QMenu
            menu = QMenu(self)
            open_file_action = menu.addAction("Open file")
            open_action = menu.addAction("Open folder")
            menu.addSeparator()
            stop_resume_action = menu.addAction("Stop / Resume")
            restart_action = menu.addAction("Restart")
            menu.addSeparator()
            copy_action = menu.addAction("Copy link")
            delete_action = menu.addAction("Delete")

            resolved_file = self._resolve_task_file(task)
            has_valid_file = (status == "Completed") and bool(resolved_file)
            open_file_action.setEnabled(has_valid_file)
            open_action.setEnabled(bool(dest_folder))

            is_in_progress = status in ("Running", "Pending", "Stopped")
            is_finished = status in ("Completed", "Failed")
            stop_resume_action.setEnabled(is_in_progress)
            restart_action.setEnabled(is_finished)

            action = menu.exec(frame.mapToGlobal(pos))
            if action == open_file_action and has_valid_file:
                self.open_specific_file(resolved_file)
            elif action == open_action:
                self.open_specific_folder(dest_folder, resolved_file)
            elif action == stop_resume_action and is_in_progress:
                if status in ("Running", "Pending"):
                    self.stop_queue_item(index)
                else:
                    self.restart_queue_item(index)
            elif action == restart_action and is_finished:
                self.restart_queue_item(index)
            elif action == copy_action and url:
                QApplication.clipboard().setText(url)
            elif action == delete_action:
                self.delete_queue_item(index)

    def open_specific_file(self, file_path):
        try:
            p = os.path.realpath(os.path.expanduser(file_path))
            if os.path.isfile(p):
                if self.is_windows: os.startfile(p)
                elif sys.platform == "darwin": subprocess.Popen(["open", p])
                else: subprocess.Popen(["xdg-open", p])
        except Exception as e:
            self.add_to_log(f">>> Failed to open file: {e}")

    def delete_queue_item(self, index):
        if 0 <= index < len(self.download_queue):
            task = self.download_queue[index]
            if task["status"] == "Running":
                task["status"] = "Stopped"
                self.remove_task_by_ref(task)
                self.cancel_download()
            else:
                self.remove_task_by_ref(task)

    def remove_task_by_ref(self, task):
        if task in self.download_queue:
            self.download_queue.remove(task)
            self.save_history()
            self._do_update_queue_ui()

    def open_specific_folder(self, folder_path, file_path=None):
        try:
            target_file = ""
            if file_path:
                cand = os.path.realpath(os.path.expanduser(file_path))
                if os.path.isfile(cand):
                    target_file = cand

            if target_file:
                if self.is_windows:
                    win_file = os.path.normpath(target_file)
                    subprocess.Popen(f'explorer /select,"{win_file}"')
                    return
                if sys.platform == "darwin":
                    subprocess.Popen(["open", "-R", target_file])
                    return
                try:
                    from pathlib import Path
                    file_uri = Path(target_file).as_uri().replace("'", "%27")
                    clean_env = os.environ.copy()
                    clean_env.pop("LD_LIBRARY_PATH", None)
                    clean_env.pop("GTK_PATH", None)
                    res = subprocess.run(
                        [
                            "gdbus", "call", "--session",
                            "--dest", "org.freedesktop.FileManager1",
                            "--object-path", "/org/freedesktop/FileManager1",
                            "--method", "org.freedesktop.FileManager1.ShowItems",
                            f"['{file_uri}']", ""
                        ],
                        env=clean_env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=3,
                    )
                    if res.returncode == 0:
                        return
                except Exception:
                    pass
                folder_path = os.path.dirname(target_file)

            p = os.path.realpath(os.path.expanduser(folder_path)) if folder_path else ""
            if p and os.path.exists(p):
                if self.is_windows:
                    os.startfile(p)
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", p])
                else:
                    subprocess.Popen(["xdg-open", p])
        except Exception as e:
            self.add_to_log(f">>> Failed to open folder: {e}")

    def toggle_queue_item_state(self, index):
        if 0 <= index < len(self.download_queue):
            task = self.download_queue[index]
            status = task.get("status")
            if status in ("Running", "Pending"):
                self.stop_queue_item(index)
            elif status == "Completed":
                self.open_specific_folder(task.get("dest_folder", ""), self._resolve_task_file(task))
            else:
                self.restart_queue_item(index)

    def stop_queue_item(self, index):
        if 0 <= index < len(self.download_queue):
            if self.download_queue[index]["status"] == "Running":
                self.download_queue[index]["status"] = "Stopped" # Força o novo status
                self.cancel_download()
            elif self.download_queue[index]["status"] == "Pending":
                self.download_queue[index]["status"] = "Stopped"
                self.update_queue_ui()
                self.save_history()

    def _get_video_output_template(self, url):
        if any(d in url.lower() for d in self.social_domains):
            return "%(uploader)s [%(id)s].%(ext)s"
        tmpl_map = {
            "Title (Default)": "%(title)s.%(ext)s",
            "Title + Video ID": "%(title)s [%(id)s].%(ext)s",
            "Title + Format ID": "%(title)s [%(format_id)s].%(ext)s",
            "Title + Resolution": "%(title)s [%(resolution)s].%(ext)s",
        }
        selected = self.config_data.get("General", {}).get("file_template", "Title (Default)")
        return tmpl_map.get(selected, "%(title)s.%(ext)s")
    
    def _refresh_task_with_current_settings(self, task):
        old_cmd = task.get("cmd", [])
        if not old_cmd:
            return
        gen_cfg = self.config_data.get("General", {})

        if task.get("is_convert"):
            cmd = list(old_cmd)
            old_dst = cmd[-1]

            # Localiza o arquivo de origem pelo flag "-i" (independe do Debug mode)
            src = ""
            if "-i" in cmd:
                i_idx = cmd.index("-i")
                if i_idx + 1 < len(cmd) - 1:
                    src = cmd[i_idx + 1]

                # Sincroniza "-loglevel verbose" apenas no cabeçalho (antes de "-i")
                header = cmd[:i_idx]
                if "-loglevel" in header:
                    lvl_idx = header.index("-loglevel")
                    if lvl_idx + 1 < len(header):
                        del cmd[lvl_idx:lvl_idx + 2]
                        i_idx -= 2
                if gen_cfg.get("debug_mode", False):
                    cmd[i_idx:i_idx] = ["-loglevel", "verbose"]
            ext = os.path.splitext(old_dst)[1].lower().lstrip(".")
            is_vid = ext in {"mp4", "mkv", "webm", "mov", "avi"}

            save_dir = os.path.expanduser(gen_cfg.get("video_path") if is_vid else gen_cfg.get("audio_path"))
            os.makedirs(save_dir, exist_ok=True)
            new_dst = os.path.join(save_dir, os.path.basename(old_dst)).replace("\\", "/")
            if src and os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(new_dst)):
                stem, dot_ext = os.path.splitext(os.path.basename(old_dst))
                new_dst = os.path.join(save_dir, f"{stem}_new{dot_ext}").replace("\\", "/")
            cmd[-1] = new_dst

            if gen_cfg.get("custom_profile", False):
                crf = str(gen_cfg.get("custom_crf", "18")).strip()
                if not crf.isdigit() or not (0 <= int(crf) <= 51):
                    crf = "18"
                v_preset = gen_cfg.get("custom_preset", "faster")
                v_cpu = gen_cfg.get("custom_cpu_used", "4")
            else:
                prof = gen_cfg.get("conv_profile", "High Quality")
                crf = "18" if prof == "High Quality" else ("20" if prof == "Balanced" else "22")
                v_preset = "faster"
                v_cpu = "4"

            for idx, arg in enumerate(cmd[:-1]):
                if arg == "-crf":
                    cmd[idx + 1] = crf
                elif arg == "-preset":
                    cmd[idx + 1] = v_preset
                elif arg == "-cpu-used":
                    cmd[idx + 1] = v_cpu

            task["cmd"] = cmd
            task["dest_folder"] = save_dir
            task["file_path"] = new_dst
            return

        url = old_cmd[-1]
        is_video = "-x" not in old_cmd

        def _get_opt(flag):
            for idx in range(len(old_cmd) - 2, -1, -1):
                if old_cmd[idx] == flag:
                    return old_cmd[idx + 1]
            return None

        out_ext = (
            _get_opt("--recode-video")
            or _get_opt("--remux-video")
            or _get_opt("--merge-output-format")
            or _get_opt("--audio-format")
            or ""
        ).lower()

        new_cmd = self.build_base_cmd(url=url)
        if not is_video:
            new_cmd.append("-x")
            if out_ext:
                new_cmd.extend(["--audio-format", out_ext])

        tab_cfg = self.config_data[self.TAB_VID if is_video else self.TAB_AUD]
        if tab_cfg.get("thumb") and out_ext not in ("webm", "wav"):
            new_cmd.append("--embed-thumbnail")
        if tab_cfg.get("meta") and out_ext != "wav":
            new_cmd.extend([
                "--embed-metadata",
                "--parse-metadata", "%(playlist_index|)s:%(track_number)s",
                "--parse-metadata", "%(release_year,release_date,date,upload_date).4s:%(meta_date)s",
                "--parse-metadata", "%(album_artist,creator,channel|)s:%(meta_album_artist)s"
            ])

        if is_video:
            for flag in ("--write-subs", "--write-auto-subs"):
                if flag in old_cmd:
                    new_cmd.append(flag)
            for flag in ("--sub-langs", "--convert-subs"):
                val = _get_opt(flag)
                if val is not None:
                    new_cmd.extend([flag, val])
            if "--embed-subs" in old_cmd and out_ext != "webm":
                new_cmd.append("--embed-subs")
            if out_ext == "webm":
                new_cmd = [a for a in new_cmd if a not in ("--embed-thumbnail", "--embed-subs")]

        for flag in ("-S", "-f", "--merge-output-format", "--remux-video", "--recode-video", "--postprocessor-args", "--audio-quality"):
            val = _get_opt(flag)
            if val is not None:
                new_cmd.extend([flag, val])

        dest_folder = os.path.expanduser(gen_cfg.get("video_path") if is_video else gen_cfg.get("audio_path"))
        if is_video:
            o_tmpl = self._get_video_output_template(url)
            new_cmd.extend(["-o", f"{dest_folder}/{o_tmpl}", "-o", f"subtitle:{dest_folder}/subtitles/{o_tmpl}", url])
        else:
            new_cmd.extend(["-o", f"{dest_folder}/%(playlist_index&{{}}. |)s%(title)s.%(ext)s", url])

        task["cmd"] = new_cmd
        task["dest_folder"] = dest_folder
        task.pop("file_path", None)

    def restart_queue_item(self, index):
        if 0 <= index < len(self.download_queue):
            task = self.download_queue[index]
            try:
                self._refresh_task_with_current_settings(task)
            except Exception as e:
                self.add_to_log(f">>> Warning: Could not reload settings on restart ({e}).")
            task["status"] = "Pending"
            task["progress"] = 0
            task.pop("progress_text", None)
            task.pop("footer_progress_text", None)
            self.update_queue_ui()
            self.save_history()
            if not getattr(self, 'is_queue_running', False):
                self.process_next_in_queue()
    
    def _update_queue_row(self, row, index, task, queue_len):
        status = task.get("status", "Pending")
        is_active = (status == "Running")

        row["name"].setText(task.get("name", "Media Task"))

        if is_active:
            row["progress"].setVisible(True)
            row["progress"].setValue(task.get("progress", 0))
            row["progress"].setRange(0, 0 if task.get("is_convert") else 100)
            row["status"].setText(task.get("progress_text", "Starting..."))
            row["status"].setStyleSheet(f"color: {COLORS['muted']}; font-size: 11px; font-weight: bold;")
            self._set_action_icon(row["action"], "stop", "⏹")
        else:
            row["progress"].setVisible(False)
            if status == "Completed":
                final_status = "Converted" if task.get("is_convert") else "Downloaded"
                row["status"].setText(final_status)
                row["status"].setStyleSheet(f"color: {COLORS['muted']}; font-size: 11px; font-weight: bold;")
                self._set_action_icon(row["action"], "folder", "📁")
            elif status == "Failed":
                row["status"].setText("Failed")
                row["status"].setStyleSheet(f"color: {COLORS['danger']}; font-size: 11px; font-weight: bold;")
                self._set_action_icon(row["action"], "restart", "↺")
            elif status == "Stopped":
                row["status"].setText("Stopped")
                row["status"].setStyleSheet(f"color: {COLORS['muted']}; font-size: 11px; font-weight: bold;")
                self._set_action_icon(row["action"], "play", "▶")
            else:
                row["status"].setText("Queued")
                row["status"].setStyleSheet(f"color: {COLORS['muted']}; font-size: 11px; font-weight: bold;")
                self._set_action_icon(row["action"], "stop", "⏹")

        is_selected = (task is getattr(self, "selected_task", None))
        border = f"1px solid {COLORS['blue']}" if is_selected else "1px solid transparent"
        row["frame"].setStyleSheet(
            f"QFrame#queueCard {{ background-color: {COLORS['input']}; border: {border}; border-radius: 8px; }}"
        )

        row["frame"].setProperty("queue_index", index)
        row["action"].setProperty("queue_index", index)
        row["up"].setProperty("queue_index", index)
        row["down"].setProperty("queue_index", index)
        row["remove"].setProperty("queue_index", index)

        row["frame"].setVisible(True)
        row["remove"].setEnabled(True)

        has_up = index > 0
        has_down = index < queue_len - 1

        row["up"].setEnabled(has_up)
        row["down"].setEnabled(has_down)

        weight = "normal"
        color = COLORS['text']
        row["name"].setStyleSheet(f"font-size: 13px; font-weight: {weight}; color: {color};")

    def update_queue_ui(self):
        self.queue_update_timer.start(200)
        
    def update_single_queue_row(self):
        """Atualiza os textos/barra do card ativo na Activity e apenas o label de status no rodapé."""
        for i, task in enumerate(self.download_queue):
            if task.get("status") == "Running":
                status_txt = task.get("progress_text", "Starting...")
                footer_txt = task.get("footer_progress_text", status_txt)
                
                # Atualiza somente o texto resumido no rodapé da tela principal (mantendo self.progress oculta)
                if getattr(self, "progress_label", None) and not self.is_updating:
                    self.progress_label.setText(footer_txt)
                    if self.progress_label.styleSheet() != "font-size: 11px;":
                        self.progress_label.setStyleSheet("font-size: 11px;")

                # Atualiza o card individual completo dentro da aba Activity
                if hasattr(self, "queue_rows") and i < len(self.queue_rows):
                    row = self.queue_rows[i]
                    row["progress"].setValue(task.get("progress", 0))
                    row["status"].setText(status_txt)
                break
                
    def paste_url_btn(self):
        try:
            text = QApplication.clipboard().text().strip()[:2000]
            self.main_entry.setText(text); self.evaluate_ui_state()
            if not self.is_busy and not self.is_updating:
                if self.is_valid_media_url(text): self.reset_status("URL Detected!"); self.schedule_reset()
                else: self.reset_status("Invalid URL.", COLORS["danger"]); self.schedule_reset()
        except Exception:
            pass

    def _do_update_queue_ui(self):
        if hasattr(self, 'queue_btn'):
            active_count = sum(1 for t in self.download_queue if t.get("status") in ["Pending", "Running"])
            if active_count > 0:
                self.queue_btn.setText(f" Activity ({active_count})")
            else:
                self.queue_btn.setText(" Activity")
            
        if not hasattr(self, "queue_rows"): self.queue_rows = []
        if not hasattr(self, "empty_label"):
            self.empty_label = QLabel("List is empty.")
            self.empty_label.setObjectName("muted")
            self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.history_layout.addWidget(self.empty_label)

        self.setUpdatesEnabled(False)
        try:
            if not self.download_queue:
                self.history_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.empty_label.setVisible(True)
                for row in self.queue_rows: row["frame"].setVisible(False)
                return

            self.history_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            self.empty_label.setVisible(False)

            while len(self.queue_rows) < len(self.download_queue):
                self.queue_rows.append(self._create_queue_row())

            for i, task in enumerate(self.download_queue):
                self._update_queue_row(self.queue_rows[i], i, task, len(self.download_queue))
                # Todas as tarefas sempre visíveis, unificando a fila!
                self.queue_rows[i]["frame"].setVisible(True)

            for index in range(len(self.download_queue), len(self.queue_rows)):
                self.queue_rows[index]["frame"].setVisible(False)
        finally:
            self.setUpdatesEnabled(True)

    def clear_entire_queue(self):
        self.queue_generation += 1
        if getattr(self, 'is_queue_running', False) and self.download_queue:
            running_idx = None
            for i, t in enumerate(self.download_queue):
                if t["status"] == "Running": running_idx = i; break
            if running_idx is not None: self.download_queue = [self.download_queue[running_idx]]
            else: self.download_queue.clear()
        else:
            self.download_queue.clear()
        self.save_history()
        self.update_queue_ui()

    def move_queue_item(self, index, direction):
        n_idx = index + direction
        if 0 <= n_idx < len(self.download_queue):
            self.download_queue[index], self.download_queue[n_idx] = self.download_queue[n_idx], self.download_queue[index]
            self.save_history()
            self._do_update_queue_ui()

    def _build_ui(self):
        root = QWidget(); self.setCentralWidget(root)
        main_layout = QVBoxLayout(root); main_layout.setContentsMargins(40, 25, 40, 20); main_layout.setSpacing(20)

        # CABEÇALHO
        top_bar = QHBoxLayout(); top_bar.setSpacing(28); main_layout.addLayout(top_bar)
        brand = QHBoxLayout(); brand.setSpacing(8); top_bar.addLayout(brand)

        logo = QLabel(); logo.setFixedSize(32, 32); logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_path = os.path.join(bin_path, "icons", "logo.png").replace("\\", "/")
        if os.path.exists(logo_path): logo.setPixmap(QPixmap(logo_path).scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        brand.addWidget(logo)

        title_box = QVBoxLayout(); title_box.setSpacing(0); title_box.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        title = QLabel("CopynDown"); title.setObjectName("title")
        version = QLabel(f"Version {self.version}"); version.setObjectName("version"); version.setStyleSheet("font-size: 11px;")
        title_box.addWidget(title); title_box.addWidget(version); brand.addLayout(title_box)

        self.nav_frame = QFrame(); self.nav_frame.setObjectName("navFrame"); self.nav_frame.setFixedHeight(40); self.nav_frame.setMinimumWidth(455)
        nav_layout = QHBoxLayout(self.nav_frame); nav_layout.setContentsMargins(3, 3, 3, 3); nav_layout.setSpacing(3)
        top_bar.addWidget(self.nav_frame, 1, Qt.AlignmentFlag.AlignHCenter)

        self.tab_buttons = {}
        for tab in self.tabs:
            btn = PillButton(tab); btn.setObjectName("pill")
            btn.clicked.connect(lambda checked=False, name=tab: self.select_tab(name))
            nav_layout.addWidget(btn); self.tab_buttons[tab] = btn

        self.settings_btn = self._footer_btn(" Settings", 100, "settings"); self.settings_btn.clicked.connect(self.show_settings)
        top_bar.addWidget(self.settings_btn, 0, Qt.AlignmentFlag.AlignRight)

        # ÁREA CENTRAL COM ABAS INVISÍVEIS (STACKED WIDGET)
        self.main_card = QFrame(); self.main_card.setObjectName("mainCard")
        main_layout.addWidget(self.main_card, 1)
        card_layout = QVBoxLayout(self.main_card); card_layout.setContentsMargins(0, 0, 0, 0)
        
        self.main_stack = QStackedWidget()
        card_layout.addWidget(self.main_stack)
        
        # --- PÁGINA 1: PRINCIPAL (Downloader) ---
        self.home_page = QWidget()
        self.home_layout = QVBoxLayout(self.home_page); self.home_layout.setContentsMargins(40, 20, 40, 20); self.home_layout.setSpacing(20)
        self.home_layout.addSpacing(10) # Restaura o espaçamento superior da v3.0.9
        self.main_stack.addWidget(self.home_page)

        self.desc_label = QLabel("Video Downloader"); self.desc_label.setObjectName("muted"); self.desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.home_layout.addWidget(self.desc_label); self.home_layout.addSpacing(-8)

        self.input_frame = QFrame(); self.input_frame.setObjectName("inputFrame"); self.input_frame.setFixedHeight(47)
        input_layout = QHBoxLayout(self.input_frame); input_layout.setContentsMargins(8, 5, 6, 5); input_layout.setSpacing(8)
        self.main_entry = QLineEdit(); self.main_entry.setObjectName("mainEntry"); self.main_entry.setPlaceholderText("Paste URL here")
        self.main_entry.textChanged.connect(self.schedule_ui_evaluation)
        
        self.main_btn = QPushButton("Paste"); self.main_btn.setObjectName("primaryButton"); self.main_btn.setFixedSize(75, 36)
        self.main_btn.clicked.connect(self.paste_url_btn) 
        
        def on_entry_focus_in(event):
            QLineEdit.focusInEvent(self.main_entry, event)
            self.on_clipboard_change()
        self.main_entry.focusInEvent = on_entry_focus_in
        self.main_entry.returnPressed.connect(self.trigger_download_from_url_entry)
        
        input_layout.addWidget(self.main_entry, 1); input_layout.addWidget(self.main_btn)
        self.home_layout.addWidget(self.input_frame)

        self.lbl_1, self.menu_1 = self._field("Quality", ["2160p (4K)", "1440p (QHD)", "1080p (AV1/VP9)", "1080p (H.264)", "720p", "480p", "360p"])
        self.lbl_2, self.menu_2 = self._field("Format", ["MP4", "MKV", "WEBM"])
        self.lbl_3, self.menu_3 = self._field("Video Codec", ["Copy", "H.264", "H.265", "VP9"])
        self.lbl_4, self.menu_4 = self._field("Audio Codec", ["Copy", "AAC", "MP3", "FLAC", "ALAC", "Opus", "None (Video Only)"])

        self.options_frame = QWidget()
        opt_lay = QVBoxLayout(self.options_frame); opt_lay.setContentsMargins(0, 0, 0, 0); opt_lay.setSpacing(15)
        self.row1_widget = QWidget()
        row1_layout = QGridLayout(self.row1_widget); row1_layout.setContentsMargins(0, 5, 0, 0); row1_layout.setHorizontalSpacing(20); row1_layout.setVerticalSpacing(13)
        row1_layout.addWidget(self.lbl_1, 0, 0); row1_layout.addWidget(self.menu_1, 1, 0)
        row1_layout.addWidget(self.lbl_2, 0, 1); row1_layout.addWidget(self.menu_2, 1, 1)
        opt_lay.addWidget(self.row1_widget, 0, Qt.AlignmentFlag.AlignHCenter)
        self.row2_widget = QWidget()
        row2_layout = QGridLayout(self.row2_widget); row2_layout.setContentsMargins(0, 0, 0, 0); row2_layout.setHorizontalSpacing(20); row2_layout.setVerticalSpacing(13)
        row2_layout.addWidget(self.lbl_3, 0, 0); row2_layout.addWidget(self.menu_3, 1, 0)
        row2_layout.addWidget(self.lbl_4, 0, 1); row2_layout.addWidget(self.menu_4, 1, 1)
        opt_lay.addWidget(self.row2_widget, 0, Qt.AlignmentFlag.AlignHCenter)
        self.home_layout.addWidget(self.options_frame)

        self.switches_container = QWidget()
        switches_layout = QVBoxLayout(self.switches_container); switches_layout.setSpacing(16); switches_layout.setContentsMargins(0, 0, 0, 0)
        
        self.switch_advanced = Switch("Advanced selection")
        self.switch_advanced.clicked.connect(self.on_advanced_toggle)
        self.switch_extract_audio = Switch("Extract original audio")
        self.switch_extract_audio.toggled.connect(self.on_extract_audio_toggle)
        
        self.switch_subtitles = Switch("Download subtitles")
        self.switch_subtitles.setChecked(self.config_data[self.TAB_VID].get("native_subs", False) or self.config_data[self.TAB_VID].get("auto_subs", False))
        
        self.subtitles_row_widget = QWidget(); self.subtitles_row_widget.setFixedHeight(30)
        subtitles_row = QHBoxLayout(self.subtitles_row_widget); subtitles_row.setContentsMargins(0, 0, 0, 0); subtitles_row.setSpacing(8); subtitles_row.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        
        self.switch_subtitles.setFixedHeight(20)
        subtitles_row.addWidget(self.switch_subtitles, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        subtitles_row.addSpacing(8)
        self.subs_embed_check = QCheckBox("Embed subtitles"); self.subs_embed_check.setObjectName("fieldCheck"); self.subs_embed_check.setFixedHeight(20); self.subs_embed_check.setChecked(self.config_data[self.TAB_VID].get("embed_subs", False))
        subtitles_row.addWidget(self.subs_embed_check, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        subtitles_row.addSpacing(8)
        subs_lang_label = QLabel("Lang:"); subs_lang_label.setObjectName("fieldLabel"); subtitles_row.addWidget(subs_lang_label)
        self.subs_lang_combo = QComboBox(); self.subs_lang_combo.setObjectName("subtitleCombo")
        self.subs_lang_combo.addItems(list(self.lang_map.values())[1:])
        self.subs_lang_combo.setFixedWidth(140)
        self.subs_lang_combo.setCurrentText(self.lang_map.get(self.config_data[self.TAB_VID].get("langs", "en"), "English"))
        subtitles_row.addWidget(self.subs_lang_combo)
        subtitles_row.addSpacing(8)
        subs_trans_label = QLabel("Translate:"); subs_trans_label.setObjectName("fieldLabel"); subtitles_row.addWidget(subs_trans_label)
        self.subs_trans_combo = QComboBox(); self.subs_trans_combo.setObjectName("subtitleCombo")
        self.subs_trans_combo.addItems(list(self.lang_map.values()))
        self.subs_trans_combo.setFixedWidth(140)
        self.subs_trans_combo.setCurrentText(self.lang_map.get(self.config_data[self.TAB_VID].get("trans_langs", "none"), "None"))
        subtitles_row.addWidget(self.subs_trans_combo)
        subtitles_row.addStretch(1)

        self.subs_extra_widgets = [self.subs_embed_check, subs_lang_label, self.subs_lang_combo, subs_trans_label, self.subs_trans_combo]
        for widget in self.subs_extra_widgets: widget.setVisible(False)

        def on_subtitles_toggle():
            self.evaluate_ui_state()
        self.switch_subtitles.toggled.connect(on_subtitles_toggle)

        switches_layout.addWidget(self.subtitles_row_widget)
        switches_layout.addWidget(self.switch_advanced, 0, Qt.AlignmentFlag.AlignLeft)
        switches_layout.addWidget(self.switch_extract_audio, 0, Qt.AlignmentFlag.AlignLeft)
        self.switches_container.setFixedWidth(690)
        self.home_layout.addWidget(self.switches_container, 0, Qt.AlignmentFlag.AlignHCenter)

        self.action_frame = QWidget()
        actions = QHBoxLayout(self.action_frame); actions.setContentsMargins(0, 13, 0, 13); actions.setSpacing(20); actions.addStretch(1)
        self.btn_download = QPushButton("Download media"); self.btn_download.setObjectName("primaryButton"); self.btn_download.setFixedWidth(150); self.btn_download.setStyleSheet("min-height: 24px; font-size: 13px;")
        self.btn_download.clicked.connect(self.handle_unified_download)
        self.btn_cancel = QPushButton("Stop"); self.btn_cancel.setObjectName("dangerButton"); self.btn_cancel.setFixedWidth(150); self.btn_cancel.setStyleSheet("min-height: 24px; font-size: 13px;"); self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel_download)
        actions.addWidget(self.btn_download); actions.addWidget(self.btn_cancel); actions.addStretch(1)
        self.home_layout.addWidget(self.action_frame)
        
        self.home_layout.addStretch(1)

        # --- PÁGINA 2: QUEUE (Histórico) ---
        self.queue_page = QWidget()
        self.queue_page_layout = QVBoxLayout(self.queue_page); self.queue_page_layout.setContentsMargins(30, 20, 30, 20); self.queue_page_layout.setSpacing(10)
        self.main_stack.addWidget(self.queue_page)
        
        queue_header = QHBoxLayout()
        self.btn_back = QPushButton(" Back")
        self.btn_back.setObjectName("browseButton")
        self.btn_back.setFixedWidth(85)
        self.btn_back.setProperty("icon_name", "back")
        self.set_button_icon(self.btn_back, "back")
        self.btn_back.clicked.connect(lambda: self.main_stack.setCurrentIndex(0))

        def on_back_enter(event):
            QPushButton.enterEvent(self.btn_back, event)
            if self.btn_back.isEnabled():
                self.set_button_icon(self.btn_back, "back", theme="dark")

        def on_back_leave(event):
            QPushButton.leaveEvent(self.btn_back, event)
            self.set_button_icon(self.btn_back, "back")

        self.btn_back.enterEvent = on_back_enter
        self.btn_back.leaveEvent = on_back_leave
        queue_title = QLabel("Activity")
        queue_title.setStyleSheet("font-size: 16px; font-weight: bold;")
        queue_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Espaçador invisível para manter o título perfeitamente centralizado no topo
        spacer_header = QWidget()
        spacer_header.setFixedWidth(80)
        
        queue_header.addWidget(self.btn_back)
        queue_header.addWidget(queue_title, 1)
        queue_header.addWidget(spacer_header)
        self.queue_page_layout.addLayout(queue_header)

        self.history_scroll = QScrollArea(); self.history_scroll.setWidgetResizable(True); self.history_scroll.setObjectName("settingsScroll")
        self.history_content = QWidget(); self.history_content.setStyleSheet("background-color: transparent;")
        self.history_layout = QVBoxLayout(self.history_content); self.history_layout.setAlignment(Qt.AlignmentFlag.AlignTop); self.history_layout.setSpacing(8)
        self.history_scroll.setWidget(self.history_content)
        self.queue_page_layout.addWidget(self.history_scroll, 1)

        # RODAPÉ DA QUEUE (Histórico)
        queue_footer = QHBoxLayout()
        queue_footer.setContentsMargins(0, 5, 0, 0)
        
        self.btn_open_location = self._footer_btn(" Open location", 130, "folder")
        self.btn_open_location.setObjectName("browseButton")
        self.btn_open_location.clicked.connect(self.open_folder)

        def on_open_loc_enter(event):
            QPushButton.enterEvent(self.btn_open_location, event)
            if self.btn_open_location.isEnabled():
                self.set_button_icon(self.btn_open_location, "folder", theme="dark")

        def on_open_loc_leave(event):
            QPushButton.leaveEvent(self.btn_open_location, event)
            self.set_button_icon(self.btn_open_location, "folder")

        self.btn_open_location.enterEvent = on_open_loc_enter
        self.btn_open_location.leaveEvent = on_open_loc_leave
        
        self.btn_clear = QPushButton("Clear tasks")
        self.btn_clear.setObjectName("dangerButton")
        self.btn_clear.setFixedWidth(120)
        self.btn_clear.clicked.connect(self.clear_entire_queue)
        
        queue_footer.addWidget(self.btn_open_location)
        queue_footer.addStretch(1)
        queue_footer.addWidget(self.btn_clear)
        
        self.queue_page_layout.addLayout(queue_footer)

        # BARRA DE STATUS
        self.status_frame = QWidget()
        self.status_frame.setMinimumWidth(200)
        status_lay = QVBoxLayout(self.status_frame)
        status_lay.setContentsMargins(15, 0, 15, 0)
        status_lay.setSpacing(2)
        self.progress_label = QLabel("Ready!")
        self.progress_label.setObjectName("muted")
        self.progress_label.setStyleSheet("font-size: 11px;")
        status_lay.addWidget(self.progress_label, 0, Qt.AlignmentFlag.AlignCenter)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        status_lay.addWidget(self.progress)

        # RODAPÉ
        footer = QHBoxLayout(); footer.setSpacing(10); main_layout.addLayout(footer)
        
        self.queue_btn = self._footer_btn(" Activity", 120, "queue")
        self.queue_btn.clicked.connect(lambda: self.main_stack.setCurrentIndex(1))
        
        self.logs_btn = self._footer_btn(" View logs", 120, "log"); self.logs_btn.clicked.connect(self.show_logs)
        
        footer.addWidget(self.queue_btn)
        footer.addWidget(self.status_frame, 1)
        footer.addWidget(self.logs_btn)
        
        apply_ui_ux_cursors(self)

    def _field(self, label_text, values):
        label = QLabel(label_text); label.setObjectName("fieldLabel")
        combo = QComboBox(); combo.addItems(values); combo.setMinimumHeight(35); combo.setFixedWidth(335)
        return label, combo

    def _footer_btn(self, text, width, icon_name=None):
        btn = QPushButton(text)
        btn.setObjectName("smallFooter")
        btn.setFixedWidth(width)
        if icon_name:
            btn.setProperty("icon_name", icon_name)
            self.set_button_icon(btn, icon_name)
        return btn

    def set_button_icon(self, btn, icon_name, theme=None):
        active_theme = theme or CURRENT_THEME
        icon_path = os.path.join(bin_path, "icons", active_theme, f"{icon_name}.svg").replace("\\", "/")
        if os.path.exists(icon_path):
            from PySide6.QtCore import QSize
            btn.setIcon(QIcon(icon_path))
            btn.setIconSize(QSize(16, 16))

    def set_combo(self, combo, values, current=None):
        combo.clear(); combo.addItems(values)
        if current: combo.setCurrentText(current)

    def select_tab(self, tab):
        self.main_stack.setCurrentIndex(0)
        self.switch_extract_audio.setChecked(False)
        self.current_category = tab
        for k, v in self.tab_buttons.items(): v.setChecked(k == tab)
        
        is_convert = tab in (self.TAB_C_VID, self.TAB_C_AUD)
        if getattr(self, 'last_tab_is_convert', None) != is_convert:
            self.main_entry.clear()
            self.main_entry.setPlaceholderText("Select source media file..." if is_convert else "Paste URL here")
        self.last_tab_is_convert = is_convert
        
        self.main_btn.setText("Browse" if is_convert else "Paste")
        if is_convert:
            self.main_btn.setObjectName("browseButton"); self.main_btn.setStyleSheet("")
            self.main_btn.clicked.disconnect(); self.main_btn.clicked.connect(self.browse_source)
        else:
            self.main_btn.setObjectName("primaryButton"); self.main_btn.setStyleSheet("")
            self.main_btn.clicked.disconnect(); self.main_btn.clicked.connect(self.paste_url_btn)
            
        self.main_btn.style().unpolish(self.main_btn); self.main_btn.style().polish(self.main_btn)

        desc = {self.TAB_VID: "Video Downloader", self.TAB_AUD: "Audio Downloader", self.TAB_C_VID: "Video Converter", self.TAB_C_AUD: "Audio Converter"}[tab]
        self.desc_label.setText(desc)

        if tab == self.TAB_VID:
            self.lbl_1.setText("Quality"); self.set_combo(self.menu_1, ["2160p (4K)", "1440p (QHD)", "1080p (AV1/VP9)", "1080p (H.264)", "720p", "480p", "360p"], "2160p (4K)")
            self.lbl_2.setText("Format"); self.set_combo(self.menu_2, ["MP4", "MKV", "WEBM"], "MP4")
        elif tab == self.TAB_AUD:
            self.lbl_1.setText("Quality"); self.set_combo(self.menu_1, ["Auto", "High (320 kbps)", "Medium (192 kbps)", "Low (128 kbps)"], "Auto")
            self.lbl_2.setText("Format"); self.set_combo(self.menu_2, ["M4A", "MP3", "FLAC", "WAV", "Opus"], "M4A")
        elif tab == self.TAB_C_VID:
            self.lbl_1.setText("Resolution"); self.set_combo(self.menu_1, ["Copy", "2160p (4K)", "1440p (QHD)", "1080p", "720p", "480p", "360p"], "Copy")
            self.lbl_2.setText("Output Format"); self.set_combo(self.menu_2, ["MP4", "MKV", "WEBM", "MOV", "AVI"], "MP4")
            self.lbl_3.setText("Video Codec"); self.set_combo(self.menu_3, ["Copy", "H.264", "H.265", "VP9"], "Copy")
            self.lbl_4.setText("Audio Codec"); self.set_combo(self.menu_4, ["Copy", "AAC", "MP3", "FLAC", "ALAC", "Opus", "None (Video Only)"], "Copy")
        else:
            self.lbl_1.setText("Bitrate"); self.set_combo(self.menu_1, ["Auto", "320 kbps", "256 kbps", "192 kbps", "128 kbps"], "Auto")
            self.lbl_2.setText("Output Format"); self.set_combo(self.menu_2, ["M4A", "MP3", "FLAC", "WAV", "Opus", "Ogg"], "M4A")
            self.lbl_3.setText("Audio Channels"); self.set_combo(self.menu_3, ["Copy", "Stereo (2.0)", "Mono (1.0)"], "Copy")
            self.lbl_4.setText("Sample Rate"); self.set_combo(self.menu_4, ["Copy", "48000 Hz", "44100 Hz"], "Copy")

        self.update_folder_context()
        self.evaluate_ui_state()

    def browse_source(self):
        ext_video = "*.mp4 *.mkv *.webm *.mov *.avi"
        ext_audio = "*.m4a *.mp3 *.flac *.wav *.opus *.ogg"
        if self.current_category == self.TAB_C_AUD: filters = f"Audio Files ({ext_audio});;Video Files ({ext_video})"
        else: filters = f"Video Files ({ext_video});;Audio Files ({ext_audio})"
            
        start_dir = getattr(self, "last_source_browse_dir", "")
        if not start_dir or not os.path.isdir(start_dir):
            gen_cfg = self.config_data.get("General", {})
            raw_path = gen_cfg.get("audio_path") if self.current_category == self.TAB_C_AUD else gen_cfg.get("video_path")
            start_dir = os.path.expanduser(raw_path or "~")

        file = QFileDialog.getOpenFileName(self, "Select Media File", start_dir, filters)[0]
        if file:
            self.last_source_browse_dir = os.path.dirname(file)
            self.main_entry.setText(format_display_path(file))
            self.evaluate_ui_state()
            
    def on_advanced_toggle(self):
        self.evaluate_ui_state()
        if self.switch_advanced.isChecked(): 
            self.handle_unified_download()

    def on_extract_audio_toggle(self):
        state = not self.switch_extract_audio.isChecked()
        self.menu_1.setEnabled(state); self.menu_3.setEnabled(state); self.menu_4.setEnabled(state)

    def evaluate_ui_state(self, *args):
        cat = self.current_category
        is_convert = cat in [self.TAB_C_VID, self.TAB_C_AUD]

        self.progress.setVisible(self.is_updating)
        if self.is_updating:
            self.main_stack.setCurrentIndex(0)
            self.input_frame.setVisible(False)
            self.options_frame.setVisible(False)
            self.switches_container.setVisible(False)      
            self.action_frame.setVisible(False)
            return
            
        self.input_frame.setVisible(True)
        self.options_frame.setVisible(True)
        self.switches_container.setVisible(True)
        self.action_frame.setVisible(True)
        
        self._do_update_queue_ui()
        
        show_subtitles = cat == self.TAB_VID
        self.subtitles_row_widget.setVisible(show_subtitles)
        self.switch_subtitles.setVisible(show_subtitles)
        
        show_sub_options = show_subtitles and self.switch_subtitles.isChecked()
        for widget in self.subs_extra_widgets: widget.setVisible(show_sub_options)
        
        if is_convert:
            self.btn_download.setText("Convert media")
            self.row2_widget.setVisible(True)
            self.switch_advanced.setVisible(False)
            self.switch_extract_audio.setVisible(cat == self.TAB_C_AUD)
        else:
            self.btn_download.setText("Download media")
            self.row2_widget.setVisible(False)
            self.switch_advanced.setVisible(True)
            self.switch_extract_audio.setVisible(False)
            
            text = self.main_entry.text().strip()
            is_valid = self.is_valid_media_url(text)
            is_playlist = is_valid and "list=" in text.lower()
            
            self.switch_advanced.setEnabled(not is_playlist if is_valid else False)
            if is_playlist or not is_valid: 
                self.switch_advanced.setChecked(False)

    def schedule_ui_evaluation(self, event=None):
        self.ui_update_timer.start(200)
        
    def reset_status(self, text="Ready!", color=None):
        self.status_timer.stop()
        self.progress_label.setText(text)
        if color: self.progress_label.setStyleSheet(f"color: {color}; font-size: 11px;")
        else: self.progress_label.setStyleSheet("font-size: 11px;")
            
        if self.current_category in [self.TAB_C_VID, self.TAB_C_AUD] and self.is_busy and not self.is_updating:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100); self.progress.setValue(0)
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['blue']}; }}")
        self.evaluate_ui_state()

    def schedule_reset(self, time_ms=5000):
        self.status_timer.start(time_ms)

    def set_terminal_state(self, label_text, log_msg=""):
        self.progress.setRange(0, 100); self.progress.setValue(100)
        self.progress_label.setText(label_text); self.progress_label.setStyleSheet(f"color: {COLORS['danger']}; font-size: 11px;")
        self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['danger']}; }}") 
        if log_msg: self.add_to_log(log_msg)

    def status_error(self, log_msg=""): self.set_terminal_state("Process Error! (Check Logs)", log_msg)
    def status_canceled(self, log_msg=">>> Process Stopped!", label_text="Stopped!"):
        self.progress.setRange(0, 100); self.progress.setValue(100)
        self.progress_label.setText(label_text)
        self.progress_label.setStyleSheet(f"color: {COLORS['muted']}; font-size: 11px;")
        self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['muted']}; }}")
        if log_msg: self.add_to_log(log_msg)
        self.schedule_reset(3000)

    def safe_ui(self, func, *args, **kwargs):
        self.ui_signal.emit(func, args, kwargs)

    def _execute_safe_ui(self, func, args, kwargs):
        try: func(*args, **kwargs)
        except RuntimeError: pass
        except Exception as e:
            try: self.add_to_log(f">>> UI Execution Error Suppressed: {e}")
            except Exception: sys.stdout.write(f"UI Execution Error Suppressed: {e}\n")

    def is_valid_media_url(self, text_url):
        if not text_url or len(text_url) < 12: return False
        return text_url.startswith("https://") and any(d in text_url.lower() for d in self.valid_domains)

    def on_clipboard_change(self):
        try:
            if not self.config_data.get("General", {}).get("auto_paste", True) or self.current_category in [self.TAB_C_VID, self.TAB_C_AUD]: return
            text = QApplication.clipboard().text().strip()[:2000]
            if self.is_valid_media_url(text) and self.main_entry.text() != text:
                self.main_entry.setText(text); self.evaluate_ui_state()
                if not self.is_busy and not self.is_updating:
                    self.reset_status("URL Auto-Detected!"); self.schedule_reset()
        except Exception: pass

    def load_config(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r") as f:
                    l = json.load(f)
                    if "General" not in self.config_data: self.config_data["General"] = {}
                    for key in ["YouTube", "Video", "Save Video"]:
                        if key in l:
                            for k, v in l[key].items():
                                if k == "path": self.config_data["General"]["video_path"] = v
                                elif k in self.config_data[self.TAB_VID]: self.config_data[self.TAB_VID][k] = v
                    for key in ["Music", "Audio", "Save Audio"]:
                        if key in l:
                            for k, v in l[key].items():
                                if k == "path": self.config_data["General"]["audio_path"] = v
                                elif k in self.config_data[self.TAB_AUD]: self.config_data[self.TAB_AUD][k] = v
                    if "General" in l: self.config_data["General"].update(l["General"])
            except Exception as e: self.add_to_log(f">>> Warning: Could not read config.txt: {e}")

    def save_config(self):
        try:
            if not os.path.exists(bin_path): os.makedirs(bin_path)
            with open(self.config_file, "w") as f: json.dump(self.config_data, f, indent=4)
        except Exception as e: self.add_to_log(f">>> ERROR: Failed to save config.txt: {e}")

    def update_folder_context(self):
        is_video = self.current_category in [self.TAB_VID, self.TAB_C_VID]
        self.last_folder = self.config_data["General"]["video_path"] if is_video else self.config_data["General"]["audio_path"]
        
    # MÉTODOS DE HISTÓRICO:
    def load_history(self):
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data:
                        if item.get("status") == "Running":
                            item["status"] = "Stopped" # Previne travamentos de itens antigos
                        self.download_queue.append(item)
            except Exception as e: 
                self.add_to_log(f">>> Failed to load queue history: {e}")

    def save_history(self):
        # Apenas (re)inicia o timer. Se for chamado 50x em 1 segundo, ele só executará 1 vez no final.
        self.history_timer.start(1000)

    def _do_save_history(self):
        # Esta é a função que realmente escreve no disco
        try:
            clean_queue = [
                {k: v for k, v in item.items() if not k.startswith("_")}
                for item in self.download_queue
            ]
            with open(self.history_file, "w", encoding="utf-8") as f:
                json.dump(clean_queue, f, indent=4)
        except Exception as e: 
            self.add_to_log(f">>> Error saving history: {e}")
        
    def refresh_theme_colors(self):
        txt = self.progress_label.text()
        if "Complete" in txt:
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['blue']}; }}") # Barra de progresso azul padrão
            self.progress_label.setStyleSheet("font-size: 11px;") # Texto com cor padrão
        elif "Incomplete" in txt:
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['warning']}; }}")
            self.progress_label.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px;")
        elif "Error" in txt or "Failed" in txt or "Invalid" in txt:
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['danger']}; }}")
            self.progress_label.setStyleSheet(f"color: {COLORS['danger']}; font-size: 11px;")
        elif "Stopped" in txt:
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['muted']}; }}")
            self.progress_label.setStyleSheet(f"color: {COLORS['muted']}; font-size: 11px;")
        else:
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['blue']}; }}")
            self.progress_label.setStyleSheet("font-size: 11px;")
            
        icon_buttons = [
            getattr(self, 'settings_btn', None), 
            getattr(self, 'logs_btn', None), 
            getattr(self, 'queue_btn', None), 
            getattr(self, 'btn_open_location', None),
            getattr(self, 'btn_back', None)
        ]
        for btn in icon_buttons:
            if btn and btn.property("icon_name"): self.set_button_icon(btn, btn.property("icon_name"))
            
        if hasattr(self, 'queue_rows'):
            for i, row in enumerate(self.queue_rows):
                is_sel = (i < len(self.download_queue) and self.download_queue[i] is getattr(self, "selected_task", None))
                border = f"1px solid {COLORS['blue']}" if is_sel else "1px solid transparent"
                row["frame"].setStyleSheet(
                    f"QFrame#queueCard {{ background-color: {COLORS['input']}; border: {border}; border-radius: 8px; }}"
                )
                
                # Atualiza o botão de Ação (Play/Stop/Restart)
                btn_style = (f"QPushButton {{ background-color: {COLORS['button']}; color: {COLORS['text']}; border-radius: 4px; padding: 0px; font-weight: bold; font-size: 15px; }}"
                             f"QPushButton:hover {{ background-color: {COLORS['button_hover']}; }}")
                row["action"].setStyleSheet(btn_style)
                
                icon_name = row["action"].property("icon_name") or "play"
                fallback_txt = row["action"].property("fallback_text") or "▶"
                self._set_action_icon(row["action"], icon_name, fallback_txt)

                # Atualiza os botões Sub (Setas)
                btn_sub_style = (f"QPushButton {{ background-color: {COLORS['button']}; color: {COLORS['text']}; border-radius: 4px; padding: 0px; font-weight: bold; font-size: 13px; }}"
                                 f"QPushButton:hover {{ background-color: {COLORS['button_hover']}; }}"
                                 f"QPushButton:disabled {{ background-color: {COLORS['input2']}; color: {COLORS['muted2']}; }}")
                row["up"].setStyleSheet(btn_sub_style)
                row["down"].setStyleSheet(btn_sub_style)

                # Atualiza o botão de Remoção (X)
                btn_remove_style = (f"QPushButton {{ background-color: {COLORS['button']}; color: {COLORS['text']}; border-radius: 4px; padding: 0px; font-weight: bold; font-size: 13px; }}"
                                    f"QPushButton:hover {{ background-color: {COLORS['danger']}; color: white; }}"
                                    f"QPushButton:disabled {{ background-color: {COLORS['input2']}; color: {COLORS['muted2']}; }}")
                row["remove"].setStyleSheet(btn_remove_style)
                
            # Força a interface a re-aplicar as novas cores nos textos (Nome, Status, etc)
            self.update_queue_ui()

    def add_to_log(self, text):
        self.full_logs_list.append(text)
        if len(self.full_logs_list) > 5000: self.full_logs_list = self.full_logs_list[-5000:]
        if getattr(self, 'log_window', None): self.log_window.append_log(text)

    def clear_logs(self):
        self.full_logs_list = ["--- Program Logs ---"]
        if self.log_window: self.log_window.update_logs(self.full_logs_list)
        self.add_to_log(">>> Logs cleared.")

    def copy_logs(self):
        QApplication.clipboard().setText("\n".join(self.full_logs_list))
        self.add_to_log(">>> Logs copied to clipboard.")
    
    def toggle_buttons(self, state, is_downloading=True):
        self.is_busy = (state == "disabled")
        if getattr(self, 'btn_cancel', None):
            self.btn_cancel.setEnabled(state == "disabled" and is_downloading)
            
        # Abas ativas durante downloads/conversões (is_downloading=True), mas desativadas nos updates (is_downloading=False)
        tab_state = True if (state == "normal" or is_downloading) else False
        for btn in self.tab_buttons.values():
            btn.setEnabled(tab_state)
        if getattr(self, 'queue_btn', None):
            self.queue_btn.setEnabled(tab_state)

        if getattr(self, 'settings_win', None):
            try:
                if getattr(self.settings_win, 'update_btn', None):
                    can_update = (state == "normal" and not self.is_updating)
                    self.settings_win.update_btn.setEnabled(can_update)
                    if can_update:
                        self.settings_win.update_btn.setText("Check for updates")
            except RuntimeError:
                pass

    def build_base_cmd(self, is_json=False, url="", silent=False):
        cmd = [self.ytdlp_path, "-i"]
        gen_cfg = self.config_data.get("General", {})
        if gen_cfg.get("use_cookies", True):
            raw_c_path = gen_cfg.get("cookies_path", self.cookies_path_default)
            c_path = os.path.expanduser(raw_c_path)
            if c_path and not os.path.isabs(c_path):
                c_path = os.path.join(base_dir, c_path)
            c_path = c_path.replace("\\", "/")
            try:
                if os.path.exists(c_path) and os.path.getsize(c_path) > 0: cmd.extend(["--cookies", c_path])
                elif not silent: self.safe_ui(self.add_to_log, ">>> Warning: Cookies.txt file not found or empty. Continuing without cookies.")
            except Exception as e:
                if not silent: self.safe_ui(self.add_to_log, f">>> Warning: Error verifying cookies.txt ({e}). Continuing without cookies.")
        
        if gen_cfg.get("use_proxy", False):
            proxy_url = gen_cfg.get("proxy_url", "").strip()
            if proxy_url: cmd.extend(["--proxy", proxy_url])
        
        if is_json: cmd.append("-J")
        else:
            cmd.append("--newline")
            if gen_cfg.get("debug_mode", False):
                cmd.append("-v")
            
            # Garante um valor numérico válido para as retentativas (fallback para "10" se estiver vazio/inválido)
            retries = str(gen_cfg.get("max_retries", "10")).strip()
            if not retries.isdigit():
                retries = "10"
            cmd.extend(["--retries", retries])

            if gen_cfg.get("prefer_video", False): cmd.append("--no-playlist")
            
            delay = gen_cfg.get("delay_mode", "Playlist Only")
            apply = (delay == "All Downloads") or (delay == "Playlist Only" and "list=" in url.lower())
            if apply:
                # Garante valores numéricos válidos para os intervalos de espera
                s_min = str(gen_cfg.get("sleep_min", "5")).strip()
                s_max = str(gen_cfg.get("sleep_max", "10")).strip()
                s_req = str(gen_cfg.get("sleep_req", "1")).strip()
                if not s_min.isdigit(): s_min = "5"
                if not s_max.isdigit(): s_max = "10"
                if not s_req.isdigit(): s_req = "1"
                cmd.extend(["--sleep-interval", s_min, "--max-sleep-interval", s_max, "--sleep-requests", s_req])
            speed_map = {"1 MB/s": "1M", "5 MB/s": "5M", "10 MB/s": "10M", "25 MB/s": "25M", "50 MB/s": "50M"}
            speed_choice = gen_cfg.get("speed_limit", "Unlimited")
            if speed_choice in speed_map: cmd.extend(["--limit-rate", speed_map[speed_choice]])
            frag_count = str(gen_cfg.get("concurrent_fragments", "1 (Default)")).strip()
            if frag_count.isdigit() and int(frag_count) > 1:
                cmd.extend(["--concurrent-fragments", frag_count])
        return cmd

    def add_subtitle_args(self, base_cmd, cfg):
        if cfg.get("native_subs"): base_cmd.append("--write-subs")
        if cfg.get("auto_subs"): base_cmd.append("--write-auto-subs")
        if cfg.get("native_subs") or cfg.get("auto_subs"):
            src = cfg.get("langs", "en")
            tgt = cfg.get("trans_langs", "none")
            def get_variants(lang): return self.lang_variants.get(lang, [lang])
            def exact_patterns(items): return [rf"^{re.escape(item)}$" for item in items]
            
            if tgt != "none":
                translated = [f"{target}-{source}" for target in get_variants(tgt) for source in get_variants(src)]
                patterns = exact_patterns(translated)
                if cfg.get("auto_subs"):
                    target_group = "|".join(re.escape(item) for item in get_variants(tgt))
                    source_group = "|".join(re.escape(item) for item in get_variants(src))
                    patterns.append(rf"^(?:{target_group})-(?:{source_group})-(?!(?:en|pt|es|fr|de|it|ja|ko|ru|zh|nl|id|pl|th|tr|vi)(?:-|$))[A-Za-z0-9_-]+$")
            else:
                patterns = exact_patterns(get_variants(src))
            s_str = ",".join(patterns)
            base_cmd.extend(["--sub-langs", s_str, "--convert-subs", "srt"])
            if cfg.get("embed_subs"): base_cmd.append("--embed-subs")
        return base_cmd

    def trigger_download_from_url_entry(self):
        if self.btn_download.isVisible() and self.btn_download.isEnabled():
            self.btn_download.click()

    def handle_unified_download(self):
        tab = self.current_category
        if tab == self.TAB_C_VID: self.convert_media("video"); return
        elif tab == self.TAB_C_AUD: self.convert_media("audio"); return
        
        url = self.main_entry.text().strip()
        if not url: self.reset_status("URL is empty.", COLORS["danger"]); self.schedule_reset(); return
        if not self.is_valid_media_url(url): self.reset_status("Invalid URL.", COLORS["danger"]); self.schedule_reset(); return
        if not os.path.exists(self.ytdlp_path): self.status_error("ERROR: yt-dlp is missing! Please place it in the 'bin' folder."); return
        
        if self.switch_advanced.isVisible() and self.switch_advanced.isChecked():
            cfg = self.config_data[tab]
            b_cmd = self.build_base_cmd(url=url)

            if cfg.get("thumb"):
                b_cmd.append("--embed-thumbnail")
            if cfg.get("meta"):
                b_cmd.extend([
                    "--embed-metadata",
                    "--parse-metadata", "%(playlist_index|)s:%(track_number)s",
                    "--parse-metadata", "%(release_year,release_date,date,upload_date).4s:%(meta_date)s",
                    "--parse-metadata", "%(album_artist,creator,channel|)s:%(meta_album_artist)s"
                ])

            if tab == self.TAB_VID:
                o_tmpl = self._get_video_output_template(url)
            else:
                o_tmpl = "%(playlist_index&{}. |)s%(title)s.%(ext)s"
            
            
            # A correção infalível da mãozinha fantasma ao abrir a janela
            self.fix_ghost_cursor()
            
            self.manual_win = ManualSelectionDialog(url, b_cmd, o_tmpl, self)
            self.manual_win.exec()
            
            self.switch_advanced.setChecked(False)
            self.evaluate_ui_state()
            
            # Garante cursor de seta normal logo após a janela fechar
            QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
            QApplication.restoreOverrideCursor()
            return

        if tab == self.TAB_VID: self.download_video(url)
        elif tab == self.TAB_AUD: self.download_music(url)

    def download_video(self, url):
        cfg = self.config_data[self.TAB_VID].copy()
        if not self.switch_subtitles.isChecked():
            cfg["native_subs"] = False
            cfg["auto_subs"] = False
            cfg["embed_subs"] = False
        else:
            cfg["native_subs"] = True
            cfg["auto_subs"] = True
            cfg["langs"] = self.rev_lang_map.get(self.subs_lang_combo.currentText(), "en")
            cfg["trans_langs"] = self.rev_lang_map.get(self.subs_trans_combo.currentText(), "none")
            cfg["embed_subs"] = self.subs_embed_check.isChecked()
            
        r_path = os.path.expanduser(self.config_data["General"]["video_path"])
        o_tmpl = self._get_video_output_template(url)
        
        b_cmd = self.build_base_cmd(url=url)
        vfmt = self.menu_2.currentText().lower()
        if vfmt == "webm":
            cfg["embed_subs"] = False
        if cfg["thumb"] and vfmt != "webm": b_cmd.append("--embed-thumbnail")
        if cfg["meta"]:
            b_cmd.extend(["--embed-metadata", "--parse-metadata", "%(playlist_index|)s:%(track_number)s", "--parse-metadata", "%(release_year,release_date,date,upload_date).4s:%(meta_date)s", "--parse-metadata", "%(album_artist,creator,channel|)s:%(meta_album_artist)s"])

        b_cmd = self.add_subtitle_args(b_cmd, cfg)

        res_map = {"360p": "360", "480p": "480", "720p": "720", "1080p (H.264)": "1080", "1080p (AV1/VP9)": "1080", "1440p (QHD)": "1440", "2160p (4K)": "2160"}
        sq = self.menu_1.currentText()
        
        pending_logs = []
        if vfmt == "webm" and sq == "1080p (H.264)": 
            sq = "1080p (AV1/VP9)"
            pending_logs.append("[Auto-Fix] Forced VP9/Opus for WEBM.") 
        
        r = res_map[sq]
        if sq == "1080p (H.264)": s_str = f"res:{r},vcodec:avc1,aext:m4a"
        elif vfmt == "mp4": s_str = f"res:{r},aext:m4a"
        elif vfmt == "webm": s_str = f"res:{r},vcodec:vp9,aext:opus"
        elif vfmt == "mkv": s_str = f"res:{r},aext:opus"
        else: s_str = f"res:{r}"

        cmd = b_cmd + ["-S", s_str, "--merge-output-format", vfmt, "--remux-video", vfmt, "-o", f"{r_path}/{o_tmpl}", "-o", f"subtitle:{r_path}/subtitles/{o_tmpl}", url]
        self.run_command(cmd, url, pending_logs, dest_folder=r_path)

    def download_music(self, url):
        cfg = self.config_data[self.TAB_AUD]
        r_path = os.path.expanduser(self.config_data["General"]["audio_path"])
        afmt, q = self.menu_2.currentText().lower(), self.menu_1.currentText()
        b_cmd = self.build_base_cmd(url=url) + ["-x", "--audio-format", afmt]
        
        if cfg["thumb"] and afmt != "wav": b_cmd.append("--embed-thumbnail")
        if cfg["meta"] and afmt != "wav":
            b_cmd.extend(["--embed-metadata", "--parse-metadata", "%(playlist_index|)s:%(track_number)s", "--parse-metadata", "%(release_year,release_date,date,upload_date).4s:%(meta_date)s", "--parse-metadata", "%(album_artist,creator,channel|)s:%(meta_album_artist)s"])
            
        b_map = {"Low (128 kbps)": "128k", "Medium (192 kbps)": "192k", "High (320 kbps)": "320k"}
        if q != "Auto": b_cmd.extend(["--audio-quality", b_map.get(q)])
        cmd = b_cmd + ["-o", f"{r_path}/%(playlist_index&{{}}. |)s%(title)s.%(ext)s", url]
        self.run_command(cmd, url, dest_folder=r_path)
    
    def get_audio_codec(self, filepath):
        ffprobe_exe = os.path.join(bin_path, f"ffprobe{self.exe}").replace("\\", "/")
        if not os.path.exists(ffprobe_exe): ffprobe_exe = "ffprobe"
        try:
            cmd = [ffprobe_exe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name", "-of", "default=noprint_wrappers=1:nokey=1", filepath]
            res = subprocess.run(cmd, capture_output=True, text=True, startupinfo=self.startupinfo)
            if res.returncode == 0 and res.stdout.strip(): return res.stdout.strip().lower()
        except: pass
        try:
            ffmpeg_exe = os.path.join(bin_path, f"ffmpeg{self.exe}").replace("\\", "/")
            if not os.path.exists(ffmpeg_exe): ffmpeg_exe = "ffmpeg"
            cmd = [ffmpeg_exe, "-i", filepath]
            res = subprocess.run(cmd, capture_output=True, text=True, startupinfo=self.startupinfo)
            match = re.search(r'Audio:\s*([a-zA-Z0-9_]+)', res.stderr)
            if match: return match.group(1).lower()
        except: pass
        return "unknown"
    
    def convert_media(self, media_type):
        src = self.main_entry.text().strip()
        if not os.path.exists(src): self.reset_status("Source file does not exist.", COLORS["danger"]); self.schedule_reset(); return
        
        is_vid = media_type == "video"
        base = os.path.splitext(os.path.basename(src))[0]
        e_fin = self.menu_2.currentText().lower()
        s_ext = os.path.splitext(src)[1].lower()
        suf = "extracted" if not is_vid and self.switch_extract_audio.isChecked() else "converted"
        gen_cfg = self.config_data.get("General", {})
        save_dir = os.path.expanduser(gen_cfg.get("video_path") if is_vid else gen_cfg.get("audio_path"))
        
        try:
            if not os.path.exists(save_dir): os.makedirs(save_dir)
        except Exception as e:
            self.status_error(f"Folder Access Error: {e}")
            return
        dst = os.path.join(save_dir, f"{base}_{suf}.{e_fin}").replace("\\", "/")
        if src == dst: dst = os.path.join(save_dir, f"{base}_new.{e_fin}").replace("\\", "/")
        
        ff_exe = os.path.join(bin_path, f"ffmpeg{self.exe}").replace("\\", "/")
        if not os.path.exists(ff_exe):
            try:
                subprocess.run(["ffmpeg", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
                ff_exe = "ffmpeg"
            except Exception:
                self.safe_ui(self.status_error, "ERROR: FFmpeg is missing! Please check your 'bin' folder.")
                return
        cmd = [ff_exe, "-y"]
        if gen_cfg.get("debug_mode", False):
            cmd.extend(["-loglevel", "verbose"])
        cmd.extend(["-i", src])
        pending_logs = []

        if is_vid:
            vc_map = {"Copy": "copy", "H.264": "libx264", "H.265": "libx265", "VP9": "libvpx-vp9"}
            ac_map = {"Copy": "copy", "AAC": "aac", "MP3": "libmp3lame", "FLAC": "flac", "ALAC": "alac", "Opus": "libopus", "None (Video Only)": "none"}
            vc, ac = vc_map.get(self.menu_3.currentText(), "copy"), ac_map.get(self.menu_4.currentText(), "copy")
            
            if e_fin in ["mp4", "mov"] and ac == "flac":
                ac = "alac"
                pending_logs.append(f"[Auto-Fix] Swapped FLAC for ALAC for {e_fin.upper()} lossless compatibility.")
                
            r_c = self.menu_1.currentText()
            sf = None
            if r_c != "Copy" and vc != "none":
                th = {"2160p (4K)": "2160", "1440p (QHD)": "1440", "1080p": "1080", "720p": "720", "480p": "480", "360p": "360"}.get(r_c)
                if th:
                    sf = f"scale=-2:{th}"
                    if vc == "copy":
                        if e_fin == "webm":
                            vc = "libvpx-vp9"
                            pending_logs.append(f"[Auto-Fix] Forced VP9 codec to allow scaling to {th}p.")
                        else:
                            vc = "libx264"
                            pending_logs.append(f"[Auto-Fix] Forced H.264 codec to allow scaling to {th}p.")
            
            if e_fin == "avi":
                if vc in ["copy", "libx265", "libvpx-vp9"]:
                    vc = "libx264"
                    pending_logs.append("[Auto-Fix] Forced H.264 codec for AVI compatibility.")
                if ac in ["copy", "aac", "flac", "alac", "libopus"]:
                    ac = "libmp3lame"
                    pending_logs.append("[Auto-Fix] Forced MP3 codec for AVI compatibility.")
                    
            elif e_fin == "webm":
                if vc in ["copy", "libx264", "libx265"]:
                    vc = "libvpx-vp9"
                    pending_logs.append("[Auto-Fix] Forced VP9 codec for WEBM compatibility.")
                if ac in ["copy", "aac", "libmp3lame", "flac", "alac"]:
                    ac = "libopus"
                    pending_logs.append("[Auto-Fix] Forced Opus codec for WEBM compatibility.")
                    
            elif e_fin in ["mp4", "mov"]:
                if vc == "libvpx-vp9":
                    vc = "libx264"
                    pending_logs.append(f"[Auto-Fix] Forced H.264 (VP9 is incompatible with {e_fin.upper()}).")
                if ac == "libopus":
                    ac = "aac"
                    pending_logs.append(f"[Auto-Fix] Forced AAC (Opus is incompatible with {e_fin.upper()}).")
                if s_ext in [".webm", ".mkv", ".ogg"]:
                    if vc == "copy":
                        vc = "libx264"
                        pending_logs.append(f"[Auto-Fix] Forced H.264 to safely put WEBM/MKV into {e_fin.upper()}.")
                    if ac == "copy":
                        ac = "aac"
                        pending_logs.append(f"[Auto-Fix] Forced AAC audio to safely put WEBM/MKV into {e_fin.upper()}.")
            
            is_custom = gen_cfg.get("custom_profile", False)
            if is_custom:
                crf = str(gen_cfg.get("custom_crf", "18")).strip()
                if not crf.isdigit() or not (0 <= int(crf) <= 51):
                    crf = "18"
                v_preset = gen_cfg.get("custom_preset", "faster")
                v_cpu = gen_cfg.get("custom_cpu_used", "4")
            else:
                prof = gen_cfg.get("conv_profile", "High Quality")
                crf = "18" if prof == "High Quality" else ("20" if prof == "Balanced" else "22")
                v_preset = "faster"
                v_cpu = "4"
            
            if vc == "none": cmd.append("-vn")
            else:
                cmd.extend(["-c:v", vc])
                if sf: cmd.extend(["-vf", sf])
                if vc == "libvpx-vp9": cmd.extend(["-crf", crf, "-b:v", "0", "-row-mt", "1", "-cpu-used", v_cpu])
                elif vc == "libx264": cmd.extend(["-crf", crf, "-preset", v_preset, "-pix_fmt", "yuv420p"])
                elif vc == "libx265": cmd.extend(["-crf", crf, "-preset", v_preset, "-tag:v", "hvc1"])
                elif vc != "copy": cmd.extend(["-crf", crf])

            if ac == "none": cmd.append("-an")
            else:
                cmd.extend(["-c:a", ac])
                if ac not in ["copy", "flac", "alac"]: cmd.extend(["-b:a", "192k"])
        else:
            cmd.append("-vn")
            dst_fmt = self.menu_2.currentText().lower()
            if self.switch_extract_audio.isChecked():
                if dst_fmt in ["mp3", "wav", "flac", "ogg", "opus", "m4a"]:
                    src_codec = self.get_audio_codec(src)
                    copy_allowed = {"m4a": ["aac", "alac"], "mp3": ["mp3"], "flac": ["flac"], "wav": ["pcm_s16le"], "opus": ["opus"], "ogg": ["vorbis"]}
                    allowed_codecs = copy_allowed.get(dst_fmt, [])
                    if src_codec in allowed_codecs:
                        cmd.extend(["-c:a", "copy"])
                        pending_logs.append(f">>> [Smart Extract] Source codec '{src_codec}' matches '{dst_fmt.upper()}'. Proceeding with lossless direct copy.")
                    else:
                        ac_map = {"mp3": "libmp3lame", "wav": "pcm_s16le", "flac": "flac", "ogg": "libvorbis", "opus": "libopus", "m4a": "aac"}
                        ac = ac_map.get(dst_fmt)
                        cmd.extend(["-c:a", ac])
                        if dst_fmt in ["mp3", "ogg"]: cmd.extend(["-q:a", "2"])
                        elif dst_fmt in ["m4a", "opus"]: cmd.extend(["-b:a", "192k"])
                        pending_logs.append(f">>> [Smart Extract] Source codec '{src_codec}' is incompatible with '{dst_fmt.upper()}'. Recoding safely to '{ac}'.")
                else:
                    cmd.extend(["-c:a", "copy"])
            else:
                amap = {"m4a": "aac", "mp3": "libmp3lame", "flac": "flac", "wav": "pcm_s16le", "opus": "libopus", "ogg": "libvorbis"}
                ac = amap.get(dst_fmt, "copy")
                cmd.extend(["-c:a", ac])
                br, sr, ch = self.menu_1.currentText(), self.menu_4.currentText(), self.menu_3.currentText()
                if br != "Auto" and ac not in ["copy", "flac", "alac", "pcm_s16le"]: 
                    cmd.extend(["-b:a", br.replace(" kbps", "k")])
                elif br == "Auto":
                    if ac in ["libmp3lame", "libvorbis"]: cmd.extend(["-q:a", "2"])
                    elif ac in ["aac", "libopus"]: cmd.extend(["-b:a", "192k"])
                if sr != "Copy" and ac != "copy": cmd.extend(["-ar", sr.replace(" Hz", "")])
                if ch != "Copy" and ac != "copy": cmd.extend(["-ac", "2" if "Stereo" in ch else "1"])
        
        cmd.append(dst); self.run_command(cmd, base, pending_logs, dest_folder=save_dir)
    
    def fetch_task_title(self, qi):
        if qi.get("is_convert") or qi.get("_fetching_title"):
            return
        url = qi.get("url", "")
        if not url.startswith("http") or qi.get("name") != url:
            return

        qi["_fetching_title"] = True

        def worker():
            gen = self.queue_generation
            self.title_fetch_semaphore.acquire()
            try:
                if gen != self.queue_generation or qi not in self.download_queue:
                    return
                is_single_video = "--no-playlist" in qi.get("cmd", [])
                extra_args = (
                    ["--no-playlist", "--no-warnings", url]
                    if is_single_video
                    else ["--flat-playlist", "--no-warnings", "--playlist-items", "1", url]
                )
                t_cmd = self.build_base_cmd(is_json=True, silent=True) + extra_args
                res = subprocess.run(
                    t_cmd, capture_output=True, text=True, encoding="utf-8",
                    errors="replace", startupinfo=self.startupinfo, timeout=30
                )
                if gen != self.queue_generation or qi not in self.download_queue:
                    return
                if res.returncode == 0 and res.stdout.strip():
                    info = json.loads(res.stdout.strip())
                    if is_single_video:
                        n_name = info.get("title") or url
                    else:
                        p_t = info.get("playlist_title") or info.get("playlist")
                        n_name = (
                            f"[Playlist] {p_t}"
                            if p_t
                            else (
                                f"[Playlist] {info.get('title')}"
                                if "list=" in url.lower()
                                else info.get("title") or url
                            )
                        )
                    qi["name"] = n_name
                    self.safe_ui(self.update_queue_ui)
                    self.safe_ui(self.save_history)
            except Exception as e:
                if gen == self.queue_generation:
                    self.safe_ui(self.add_to_log, f"Could not fetch title: {e}")
            finally:
                qi["_fetching_title"] = False
                self.title_fetch_semaphore.release()

        threading.Thread(target=worker, daemon=True).start()

    def run_command(self, cmd, task_name="Media Task", task_logs=None, dest_folder=""):
        is_conv = self.current_category in [self.TAB_C_VID, self.TAB_C_AUD]
        qi = {
            "cmd": cmd,
            "name": task_name,
            "is_convert": is_conv,
            "logs": task_logs or [],
            "status": "Pending",
            "url": task_name,
            "dest_folder": dest_folder,
        }
        self.download_queue.insert(0, qi)
        self.save_history()
        self.safe_ui(self.update_queue_ui)

        self.fetch_task_title(qi)

        if getattr(self, "current_process", None) is None and not self.is_updating:
            self.process_next_in_queue()

    def _finish_task(self, is_conv, err, d_str, t_f=None):
        
        if t_f and (err or self.is_cancelling):
            try:
                if os.path.exists(t_f):
                    os.remove(t_f)
                    self.add_to_log(f">>> Incomplete file deleted: {os.path.basename(t_f)}")
            except Exception as e:
                self.add_to_log(f">>> Warning: Could not delete incomplete file: {e}")
        
        if self.is_cancelling:
            for t in self.download_queue:
                if t["status"] == "Running":
                    t["status"] = "Stopped"
                    break

            self.status_canceled(">>> Process Stopped!", "Stopped!")

            self.is_queue_running = False
            self.update_queue_ui()
            self.toggle_buttons("normal")
            self.save_history()
            
            QTimer.singleShot(500, self.process_next_in_queue)
            return
            
        elif not err:
            msg = f"Conversion Complete! (Total time: {d_str})" if is_conv else f"Download Complete! (Total time: {d_str})"
            self.progress_label.setText(msg); self.progress_label.setStyleSheet("font-size: 11px;") # Cor removida
            self.progress.setRange(0, 100); self.progress.setValue(100)
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['success']}; }}") 
            self.add_to_log(f">>> {msg}\n")
            self.notify_user("CopynDown", msg)
            
            # Aplica o Completed no item correto, ignorando em qual linha ele está
            for t in self.download_queue:
                if t["status"] == "Running":
                    t["status"] = "Completed"
                    break
        else:
            is_p = getattr(self, 'current_playlist_item', '') != ""
            if is_conv or is_p:
                msg = "Conversion Incomplete (Check Logs)" if is_conv else "Download Incomplete (Check Logs)"
                self.progress_label.setText(msg); self.progress_label.setStyleSheet("font-size: 11px;")
                self.progress.setRange(0, 100); self.progress.setValue(100)
                self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['warning']}; }}") 
                self.add_to_log(f">>> {msg}\n")
                self.notify_user("CopynDown", msg, QSystemTrayIcon.MessageIcon.Warning)
            else:
                self.status_error()
                self.notify_user("CopynDown", "Process Error! Check logs for details.", QSystemTrayIcon.MessageIcon.Critical)
                
            for t in self.download_queue:
                if t["status"] == "Running":
                    t["status"] = "Failed"
                    break
        
        self.update_queue_ui()
        self.save_history()
        QTimer.singleShot(2000 if err else 500, self.process_next_in_queue)
        
    def _format_eta(self, eta_str):
        if not eta_str or eta_str == "Unknown":
            return ""
        try:
            parts = [int(p) for p in eta_str.strip().split(":")]
            total_seconds = 0
            for p in parts:
                total_seconds = total_seconds * 60 + p

            days, rem = divmod(total_seconds, 86400)
            hours, rem = divmod(rem, 3600)
            minutes, seconds = divmod(rem, 60)

            if days > 0:
                return f"{days}d {hours}h" if hours > 0 else f"{days}d"
            if hours > 0:
                return f"{hours}h {minutes}m" if minutes > 0 else f"{hours}h"
            if minutes > 0:
                return f"{minutes}m {seconds}s" if seconds > 0 else f"{minutes}m"
            return f"{seconds}s"
        except ValueError:
            return ""

    def _format_download_progress(self, match, speed_text="", eta_text=""):
        raw_pct = float(match.group(1))
        pct = int(raw_pct)
        size_val, size_unit = match.group(2), match.group(3)

        base_text = f"Downloading{self.current_playlist_item}... {pct}%"
        card_text = base_text
        footer_text = base_text

        if size_val and size_unit:
            try:
                clean_unit = size_unit.replace("iB", "B")
                total_size = float(size_val)
                downloaded_size = min(total_size * (raw_pct / 100.0), total_size)
                fmt = ".1f" if clean_unit.startswith("G") else ".0f"
                card_text += f"    •    {downloaded_size:{fmt}} {clean_unit} / {total_size:{fmt}} {clean_unit}"
            except ValueError:
                card_text += f"    •    {size_val} {size_unit.replace('iB', 'B')}"

        if speed_text:
            card_text += f" ({speed_text})"

        if eta_text:
            card_text += f"    •    {eta_text} left"
            footer_text += f" ({eta_text} left)"

        return card_text, footer_text

    def process_next_in_queue(self):
        if getattr(self, 'current_process', None) is not None: 
            return
        next_task_idx = None
        
        # Lê a fila de trás para frente (de baixo para cima na interface)
        for i in range(len(self.download_queue) - 1, -1, -1):
            if self.download_queue[i]["status"] == "Pending":
                next_task_idx = i
                break

        if next_task_idx is None:
            self.is_queue_running = False
            self.update_queue_ui()
            self.toggle_buttons("normal")
            return

        task_start_time = time.time()
        self.is_queue_running = True
        
        task = self.download_queue[next_task_idx]
        task["status"] = "Running"
        task["progress"] = 0
        task.pop("progress_text", None)
        task.pop("footer_progress_text", None)
        self.fetch_task_title(task)
        self.update_queue_ui()

        cmd = task["cmd"]; is_conv = task["is_convert"]
        self.is_cancelling = False
        self.status_timer.stop()
        self.toggle_buttons("disabled"); self.current_playlist_item = ""

        if is_conv:
            self.progress.setRange(0, 0); self.progress_label.setText("Starting conversion..."); self.progress_label.setStyleSheet("font-size: 11px;")
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['blue']}; }}")
            self.add_to_log("\n>>> Starting conversion...")
        else:
            self.progress.setRange(0, 100); self.progress.setValue(0); self.progress_label.setText("Starting download..."); self.progress_label.setStyleSheet("font-size: 11px;")
            self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['blue']}; }}")
            self.add_to_log("\n>>> Starting download...")

        for log_msg in task.get("logs", []): self.add_to_log(log_msg)

        debug_mode = self.config_data.get("General", {}).get("debug_mode", False)

        def worker():
            err = False
            last_reported_progress = -1
            last_ui_update = 0.0
            last_reported_time = -1
            last_valid_speed = ""
            last_valid_eta = ""
            post_processors = (
                "[Merger]", "[ModifyChapters]", "[SplitChapters]", "[ExtractAudio]",
                "[VideoRemuxer]", "[VideoConvertor]", "[Metadata]", "[EmbedSubtitle]",
                "[EmbedThumbnail]", "[SubtitlesConvertor]", "[ThumbnailsConvertor]",
                "[FixupStretched]", "[FixupM4a]", "[FixupM3u8]", "[FixupTimestamp]",
                "[FixupDuration]"
            )
            try:
                if debug_mode:
                    import shlex
                    cmd_str = subprocess.list2cmdline(cmd) if self.is_windows else shlex.join(cmd)
                    self.safe_ui(self.add_to_log, f"[Debug] Command: {cmd_str}")

                kwargs = {'startupinfo': self.startupinfo}
                if not self.is_windows: kwargs['preexec_fn'] = os.setsid
                self.current_process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, encoding='utf-8', errors='replace', **kwargs)
                
                for line in self.current_process.stdout:
                    c = line.strip()
                    if c:
                        if "ERROR:" in c or "Invalid data found" in c: err = True; self.safe_ui(self.add_to_log, c); continue
                        if is_conv and "time=" in c:
                            el = int(time.time() - task_start_time)
                            if el != last_reported_time:
                                last_reported_time = el
                                task["progress_text"] = f"Converting... (Elapsed time: {el//60}m {el%60}s)" if el>=60 else f"Converting... (Elapsed time: {el}s)"
                                self.safe_ui(self.update_single_queue_row)
                            
                        if not is_conv and "Downloading item" in c:
                            m = re.search(r"Downloading item (\d+ of \d+)", c)
                            if m:
                                self.current_playlist_item = f" (Item {m.group(1)})"
                                last_reported_progress = -1
                                last_valid_speed = ""
                                last_valid_eta = ""
                                item_text = f"Downloading{self.current_playlist_item}..."
                                task["progress"] = 0
                                task["progress_text"] = item_text
                                task["footer_progress_text"] = item_text
                                self.safe_ui(self.update_single_queue_row)
                            
                        if is_conv:
                            task["file_path"] = cmd[-1]
                        else:
                            ignore_exts = (".srt", ".vtt", ".ass", ".lrc", ".webp", ".jpg", ".jpeg", ".png")
                            detected_file = None
                            if c.startswith("[MoveFiles] Moving file \"") and "\" to \"" in c and c.endswith("\""):
                                detected_file = c.split("\" to \"", 1)[1][:-1]
                            elif c.startswith("[Merger] Merging formats into \"") and c.endswith("\""):
                                detected_file = c[len("[Merger] Merging formats into \""):-1]
                            elif c.startswith("[ExtractAudio] Destination: "):
                                detected_file = c[len("[ExtractAudio] Destination: "):].strip()
                            elif (c.startswith("[VideoRemuxer]") or c.startswith("[VideoConvertor]")) and "Destination: " in c:
                                detected_file = c.split("Destination: ", 1)[1].strip()
                            elif c.startswith("[VideoRemuxer] Not remuxing media file \"") and "\";" in c:
                                detected_file = c.split("[VideoRemuxer] Not remuxing media file \"", 1)[1].split("\";", 1)[0]
                            elif c.startswith("[EmbedSubtitle] Embedding subtitles in \"") and c.endswith("\""):
                                detected_file = c[len("[EmbedSubtitle] Embedding subtitles in \""):-1]
                            elif c.startswith("[Metadata] Adding metadata to \"") and c.endswith("\""):
                                detected_file = c[len("[Metadata] Adding metadata to \""):-1]
                            elif c.startswith("[EmbedThumbnail]") and "Adding thumbnail to \"" in c and c.endswith("\""):
                                detected_file = c.split("Adding thumbnail to \"", 1)[1][:-1]
                            elif c.startswith("[download] Destination: "):
                                last_reported_progress = -1
                                last_valid_speed = ""
                                last_valid_eta = ""
                                cand = c[len("[download] Destination: "):].strip()
                                if not cand.lower().endswith(ignore_exts):
                                    detected_file = cand
                            elif c.startswith("[download] ") and c.endswith(" has already been downloaded"):
                                cand = c[len("[download] "):-len(" has already been downloaded")].strip()
                                if not cand.lower().endswith(ignore_exts):
                                    detected_file = cand
                            if detected_file and not detected_file.lower().endswith(ignore_exts):
                                task["file_path"] = detected_file
                            
                        if "100% of " in c or "already been downloaded" in c or "already is in target format" in c:
                            self.safe_ui(self.add_to_log, c)
                            if not is_conv:
                                task["progress"] = 100
                                self.safe_ui(self.update_single_queue_row)
                                
                        elif debug_mode or ("B/s" not in c and "ETA" not in c and "time=" not in c): 
                            self.safe_ui(self.add_to_log, c)
                            
                        if not is_conv:
                            if c.startswith(post_processors) and not self.is_cancelling:
                                pp_text = f"Post-processing{self.current_playlist_item}..."
                                if task.get("progress_text") != pp_text:
                                    task["progress"] = 100
                                    task["progress_text"] = pp_text
                                    task["footer_progress_text"] = pp_text
                                    self.safe_ui(self.update_single_queue_row)

                            if c.startswith("[download]") and " in " not in c:
                                m = self.re_progress.search(c)
                                if m and not self.is_cancelling:
                                    speed_val, speed_unit = m.group(4), m.group(5)
                                    if speed_val and speed_val != "Unknown" and speed_unit:
                                        last_valid_speed = f"{speed_val} {speed_unit.replace('iB', 'B')}"

                                    eta_clean = self._format_eta(m.group(6))
                                    if eta_clean:
                                        last_valid_eta = eta_clean

                                    now = time.monotonic()
                                    new_progress = int(float(m.group(1)))
                                    if new_progress != last_reported_progress or (now - last_ui_update) >= 1.0:
                                        last_reported_progress = new_progress
                                        last_ui_update = now
                                        card_txt, footer_txt = self._format_download_progress(
                                            m, last_valid_speed, last_valid_eta
                                        )
                                        task["progress"] = new_progress
                                        task["progress_text"] = card_txt
                                        task["footer_progress_text"] = footer_txt
                                        self.safe_ui(self.update_single_queue_row)

                return_code = self.current_process.wait()

                if return_code != 0 and not self.is_cancelling:
                    err = True
                    self.safe_ui(self.add_to_log, f">>> Process finished with error code: {return_code}")

                if is_conv: self.safe_ui(lambda: self.progress.setRange(0, 100))

                el = int(time.time() - task_start_time)
                d_str = f"{el//60}m {el%60}s" if el >= 60 else f"{el}s"
                t_f = cmd[-1] if is_conv else None

                self.safe_ui(lambda err=err, d_str=d_str, t_f=t_f: self._finish_task(is_conv, err, d_str, t_f))
                
            except Exception as e:
                self.safe_ui(self.status_error, f"SYSTEM ERROR: {e}")
                self.safe_ui(lambda: self._finish_task(is_conv, True, "0s", None))
            finally:
                self.current_process = None; 
                if getattr(self, 'btn_cancel', None): self.safe_ui(lambda: self.btn_cancel.setText("Stop"))
        threading.Thread(target=worker, daemon=True).start()

    def cancel_download(self):
        proc = self.current_process
        if proc and not self.is_cancelling:
            if getattr(self, 'btn_cancel', None):
                self.btn_cancel.setEnabled(False)
                self.btn_cancel.setText("Stopping...")
            self.is_cancelling = True
            self.add_to_log(">>> Attempting to force close process...")
            try:
                if self.is_windows:
                    res = subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True, text=True, encoding='oem', errors='replace', startupinfo=self.startupinfo, timeout=3)
                    if res.stdout: self.add_to_log(res.stdout.strip())
                    if res.stderr: self.add_to_log(res.stderr.strip())
                else: 
                    import signal
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)                    
            except Exception as e: 
                self.add_to_log(f">>> Failed to close process: {e}")
                self.is_cancelling = False

    def open_folder(self):
        try:
            p = os.path.expanduser(self.last_folder)
            if not os.path.exists(p): os.makedirs(p)
            if self.is_windows: os.startfile(os.path.realpath(p))
            elif sys.platform == "darwin": subprocess.Popen(["open", p])
            else: subprocess.Popen(["xdg-open", p])
        except Exception as e:
            QMessageBox.critical(self, "Folder Error", f"Could not open or create output folder:\n{e}")

    def fix_ghost_cursor(self):
        btn = self.sender()
        if btn:
            btn.setCursor(Qt.CursorShape.ArrowCursor)
            QTimer.singleShot(300, lambda: btn.setCursor(Qt.CursorShape.PointingHandCursor) if btn else None)

    def show_logs(self):
        self.fix_ghost_cursor()
        if not getattr(self, 'log_window', None): 
            self.log_window = LogsDialog(self)
            self.log_window.update_logs(self.full_logs_list)
        self.log_window.show()
        self.log_window.raise_()

    def show_settings(self): 
        self.fix_ghost_cursor()
        self.settings_win = SettingsDialog(self)
        self.settings_win.exec()

    def check_ytdlp_updates(self, force=False, show_message=False, btn_to_restore=None):
        last_check_file = os.path.join(bin_path, ".last_ytdlp_check").replace("\\", "/")
        def finish_ui():
            self.is_updating = False
            if btn_to_restore:
                try:
                    btn_to_restore.setEnabled(True)
                    btn_to_restore.setText("Check for updates")
                except RuntimeError: pass
            if not self.is_queue_running:
                self.toggle_buttons("normal")
                self.reset_status()
                if self.download_queue and not self.is_updating:
                    self.process_next_in_queue()
                    
        def save_last_check():
            try:
                with open(last_check_file, "w", encoding="utf-8") as f:
                    f.write(str(time.time()))
            except Exception as e:
                self.safe_ui(self.add_to_log, f">>> Warning: Could not save update check timestamp: {e}")

        if not os.path.exists(self.ytdlp_path):
            self.safe_ui(self.add_to_log, ">>> Warning: yt-dlp is missing! Update check skipped. Please check your 'bin' folder.")
            self.safe_ui(finish_ui)
            return

        if not force and os.path.exists(last_check_file):
            try:
                elapsed = time.time() - os.path.getmtime(last_check_file)
                if elapsed < 3600:
                    self.safe_ui(self.add_to_log, ">>> yt-dlp update check skipped. It was checked less than 60 minutes ago.")
                    self.safe_ui(finish_ui)
                    return
            except Exception: pass

        try:
            self.is_updating = True
            self.safe_ui(self.toggle_buttons, "disabled", False)
            self.safe_ui(self.reset_status, "Checking yt-dlp updates...")
            result = subprocess.run([self.ytdlp_path, "-U"], capture_output=True, text=True, encoding="utf-8", errors="replace", startupinfo=self.startupinfo, timeout=60)
            output = (result.stdout or "") + "\n" + (result.stderr or "")
            if output.strip():
                for line in output.splitlines():
                    if line.strip(): self.safe_ui(self.add_to_log, f"[yt-dlp update] {line.strip()}")
            if result.returncode != 0 and not output.strip():
                self.safe_ui(self.add_to_log, f">>> yt-dlp update check failed with exit code {result.returncode}.")
            save_last_check()
            if show_message:
                final_msg = "yt-dlp update check completed."
                if result.returncode == 0:
                    for line in reversed(output.splitlines()):
                        clean_line = line.strip()
                        clean_lower = clean_line.lower()
                        if "up to date" in clean_lower or "updated yt-dlp to" in clean_lower:
                            final_msg = clean_line
                            break
                def show_ytdlp_result(msg=final_msg, code=result.returncode):
                    QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                    if code == 0: QMessageBox.information(self, "yt-dlp update", msg)
                    else: QMessageBox.warning(self, "yt-dlp update", "yt-dlp update check failed. See logs for details.")
                    QApplication.restoreOverrideCursor()
                    finish_ui()
                self.safe_ui(show_ytdlp_result)
        except subprocess.TimeoutExpired:
            self.safe_ui(self.add_to_log, ">>> yt-dlp update check timed out after 60 seconds.")
            save_last_check()
            if show_message:
                def show_ytdlp_timeout():
                    QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                    QMessageBox.warning(self, "yt-dlp update", "yt-dlp update check timed out.")
                    QApplication.restoreOverrideCursor()
                    finish_ui()
                self.safe_ui(show_ytdlp_timeout)
        except Exception as e:
            err_msg = str(e) 
            self.safe_ui(self.add_to_log, f">>> yt-dlp update check error: {err_msg}")
            save_last_check()
            if show_message:
                def show_ytdlp_err(msg=err_msg):
                    QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                    QMessageBox.warning(self, "yt-dlp update", f"yt-dlp update check failed:\n{msg}")
                    QApplication.restoreOverrideCursor()
                    finish_ui()
                self.safe_ui(show_ytdlp_err)
        finally:
            if not show_message: self.safe_ui(finish_ui)

    def get_local_version(self):
        if os.path.exists(self.version_file):
            try:
                with open(self.version_file, "r", encoding='utf-8') as f: return f.read().strip()
            except Exception: pass
        return "Unknown"

    def start_github_update(self, btn=None, dialog=None, is_startup=False, check_ytdlp_after=False):
        self.is_updating = True
        self.safe_ui(self.toggle_buttons, "disabled", False)
        self.safe_ui(self.reset_status, "Checking program updates...")
        if is_startup: self.safe_ui(self.add_to_log, ">>> Checking for updates on startup...")
        def task():
            def restore_ui():
                self.is_updating = False
                if btn:
                    try:
                        btn.setEnabled(True)
                        btn.setText("Check for updates")
                    except RuntimeError: pass
                self.toggle_buttons("normal")
                self.reset_status()

            def start_ytdlp_check(force, show_message):
                threading.Thread(target=lambda: self.check_ytdlp_updates(force=force, show_message=show_message, btn_to_restore=btn), daemon=True).start()

            def continue_after_github():
                if is_startup: start_ytdlp_check(False, False)
                elif check_ytdlp_after: start_ytdlp_check(True, True)
                else: restore_ui()

            try:
                v = self.get_local_version()
                r = requests.get("https://api.github.com/repos/DanMixerBR/CopynDown/releases/latest", timeout=10)
                if r.status_code == 403: raise Exception("GitHub API rate limit exceeded.")
                r.raise_for_status()
                r_json = r.json()
                rv = re.search(r'\d+(\.\d+)+', r_json["tag_name"]).group()

                if rv != v:
                    self.safe_ui(self.add_to_log, f">>> Update available: {rv}. Please update the program.")
                    def ask_update():
                        QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                        ans = QMessageBox.question(self, "Update", f"Update available: {rv}\nUpdate now?")
                        QApplication.restoreOverrideCursor()
                        if ans == QMessageBox.StandardButton.Yes:
                            threading.Thread(target=self.do_update, daemon=True).start()
                            try:
                                if dialog: dialog.accept()
                            except RuntimeError: pass
                        else: continue_after_github()
                    self.safe_ui(ask_update)
                else:
                    self.safe_ui(self.add_to_log, f">>> Program is up to date (Version {v}).")
                    if is_startup: continue_after_github()
                    else:
                        def show_up_to_date():
                            QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                            QMessageBox.information(self, "Up to date", "You are using the latest version.")
                            QApplication.restoreOverrideCursor()
                            continue_after_github()
                        self.safe_ui(show_up_to_date)
            except Exception as e:
                err_msg = str(e)
                if is_startup:
                    self.safe_ui(self.add_to_log, f">>> Startup update check failed: {err_msg}")
                    self.safe_ui(restore_ui)
                else:
                    def show_update_error(msg=err_msg):
                        self.set_terminal_state("Update Failed!", f"ERROR: {msg}")
                        QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                        QMessageBox.critical(self, "Update Error", f"ERROR: {msg}")
                        QApplication.restoreOverrideCursor()
                        restore_ui()
                    self.safe_ui(show_update_error)
        threading.Thread(target=task, daemon=True).start()

    def do_update(self):
        try:
            self.safe_ui(lambda: (
                self.progress.setRange(0, 100), 
                self.progress_label.setText("Starting update..."), 
                self.progress_label.setStyleSheet("font-size: 11px;")
            ))
            self.safe_ui(self.add_to_log, "\n>>> Starting update...")
            
            url = "https://github.com/DanMixerBR/CopynDown/releases/latest/download/CopynDown_Windows.zip" if self.is_windows else "https://github.com/DanMixerBR/CopynDown/releases/latest/download/CopynDown_Linux.zip"
            zip_platform = "CopynDown_Windows.zip" if self.is_windows else "CopynDown_Linux.zip"
            z_path = os.path.join(base_dir, zip_platform) 
            hash_url = "https://raw.githubusercontent.com/DanMixerBR/CopynDown/refs/heads/main/hash_v2.txt"
            
            if os.path.exists(z_path): os.remove(z_path)

            self.safe_ui(self.add_to_log, "Downloading update file...")
            r = requests.get(url, stream=True, timeout=30)
            r.raise_for_status()
            
            sz = int(r.headers.get('content-length', 0))
            d = 0
            last_reported = 0

            with open(z_path, 'wb') as f:
                for chunk in r.iter_content(8192):
                    if chunk:
                        f.write(chunk); d += len(chunk)
                        if sz > 0:
                            percent = int((d / sz) * 50) 
                            if percent - last_reported >= 1 or d == sz:
                                self.safe_ui(lambda p=percent: (self.progress.setValue(p), self.progress_label.setText(f"Downloading update... {p}%")))
                                last_reported = percent

            zip_size_mb = os.path.getsize(z_path) / (1024 * 1024)
            if zip_size_mb < 100.0:
                if os.path.exists(z_path): os.remove(z_path)
                raise Exception(f"ERROR: File suspiciously small ({zip_size_mb:.1f} MB). Aborted.")

            self.safe_ui(lambda: (self.progress_label.setText("Verifying update... 50%"), self.progress.setValue(50)))
            self.safe_ui(self.add_to_log, "Verifying update file...")

            with zipfile.ZipFile(z_path, 'r') as zf: corrupt_file = zf.testzip()
            if corrupt_file is not None:
                if os.path.exists(z_path): os.remove(z_path)
                raise Exception("ERROR: The downloaded zip structure is corrupted.")
            
            self.safe_ui(self.add_to_log, "File structure verified (OK).")

            r_hash = requests.get(hash_url, timeout=10)
            if r_hash.status_code == 200:
                expected_hashes = [line.strip().lower().replace("sha256:", "") for line in r_hash.text.splitlines() if line.strip()]
                sha256_hash = hashlib.sha256()
                with open(z_path, "rb") as f:
                    for byte_block in iter(lambda: f.read(4096), b""): sha256_hash.update(byte_block)
                if sha256_hash.hexdigest().lower() not in expected_hashes:
                    if os.path.exists(z_path): os.remove(z_path)
                    raise Exception(f"Hash verification failed for {zip_platform}!")
                self.safe_ui(self.add_to_log, f"Hash verification (OK): {zip_platform}")
            else:
                if os.path.exists(z_path): os.remove(z_path)
                raise Exception("Could not download hash_v2.txt.")

            self.safe_ui(lambda: (self.progress_label.setText("Preparing update... 75%"), self.progress.setValue(75)))
            self.safe_ui(self.add_to_log, "Downloading update script...")

            s_ext = "bat" if self.is_windows else "sh"
            s_name = f"update.{s_ext}"
            s_path = os.path.join(base_dir, s_name)
            r_s = requests.get(f"https://raw.githubusercontent.com/DanMixerBR/CopynDown/refs/heads/main/{s_name}", timeout=10)
            if r_s.status_code != 200: raise Exception("Could not download update script.")

            script_hash = hashlib.sha256(r_s.content).hexdigest().lower()
            if script_hash not in expected_hashes: raise Exception(f"Hash verification failed for {s_name}!")
            with open(s_path, 'wb') as f: f.write(r_s.content)
            self.safe_ui(self.add_to_log, f"Hash verification (OK): {s_name}")

            self.safe_ui(lambda: (
                self.progress_label.setText("Update Ready! (100%)"),
                self.progress_label.setStyleSheet(f"color: {COLORS['success']}; font-size: 11px;"),
                self.progress.setStyleSheet(f"QProgressBar::chunk {{ background-color: {COLORS['success']}; }}"),
                self.progress.setValue(100)
            ))
            self.safe_ui(self.add_to_log, ">>> Update downloaded and verified successfully!")

            def finish_update():
                QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                QMessageBox.information(self, "Success", "Update Ready! The app will close to complete the update.")
                QApplication.restoreOverrideCursor()
                if os.path.exists(s_path):
                    if self.is_windows:
                        subprocess.Popen(["cmd.exe", "/c", "start", "", f"update.{s_ext}", str(os.getpid())], cwd=base_dir, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, creationflags=0x00000010)
                    else:
                        os.chmod(s_path, 0o755)
                        limpo_env = os.environ.copy()
                        limpo_env.pop("LD_LIBRARY_PATH", None)
                        limpo_env.pop("GTK_PATH", None)
                        comando_bash = f'cd "{base_dir}" && bash update.sh'
                        terminais = [['x-terminal-emulator', '-e'], ['gnome-terminal', '--'], ['konsole', '-e'], ['xfce4-terminal', '-x']]
                        abriu_terminal = False
                        for term in terminais:
                            try:
                                subprocess.Popen(term + ['bash', '-c', comando_bash], env=limpo_env, start_new_session=True)
                                abriu_terminal = True
                                break
                            except Exception: continue
                        if not abriu_terminal: subprocess.Popen(['bash', s_path], cwd=base_dir, env=limpo_env, start_new_session=True)
                os._exit(0)

            self.safe_ui(finish_update)

        except Exception as e:
            self.is_updating = False
            err_msg = str(e)
            self.safe_ui(self.set_terminal_state, "Update Failed!", f"ERROR: {err_msg}")
            self.safe_ui(self.evaluate_ui_state)
            self.safe_ui(self.toggle_buttons, "normal")
            def show_err(msg=err_msg): 
                QApplication.setOverrideCursor(Qt.CursorShape.ArrowCursor)
                QMessageBox.critical(self, "Update Error", f"ERROR: {msg}")
                QApplication.restoreOverrideCursor()
            self.safe_ui(show_err)

    def closeEvent(self, event):
        proc = self.current_process
        if proc:
            # 1. MATA O PROCESSO PRIMEIRO (Crucial para soltar o "Lock" do arquivo no SO Windows)
            try:
                if self.is_windows: 
                    subprocess.run(['taskkill', '/F', '/T', '/PID', str(proc.pid)], capture_output=True, startupinfo=self.startupinfo, timeout=2)
                else: 
                    import signal
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except: 
                pass

            # 2. OTIMIZAÇÃO: Pequeno delay para garantir que o Sistema Operacional devolva o controle do arquivo
            time.sleep(0.1)

            # 3. BLOCO ISOLADO: Tenta remover o arquivo residual de forma segura
            try:
                for task in self.download_queue:
                    if task["status"] == "Running":
                        # Garante que a exclusão pelo índice cmd[-1] ocorra apenas em conversões
                        if task.get("is_convert", False):
                            target_file = task["cmd"][-1]
                            if target_file and os.path.exists(target_file):
                                os.remove(target_file)
                        break
            except: 
                pass

        # 4. Garante que qualquer alteração pendente na fila seja salva antes de encerrar
        if getattr(self, "history_timer", None) and self.history_timer.isActive():
            self.history_timer.stop()
            self._do_save_history()
        
        event.accept()
        os._exit(0)

def main():
    if sys.platform.startswith("linux"):
        os.environ["QT_QPA_PLATFORMTHEME"] = "xdgdesktopportal"
    app = QApplication(sys.argv)
    app.setApplicationName("CopynDown")
    set_app_icon(app)
    load_app_font(app)
    app.setStyleSheet(get_app_qss())
    win = CopynDownApp()
    win.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()