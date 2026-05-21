import sys
import os
import threading
import time
import requests
import pyperclip
import yt_dlp
from datetime import datetime
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QLineEdit, QPushButton,
                             QComboBox, QProgressBar, QFileDialog, QMessageBox,
                             QScrollArea, QFrame, QMenu, QSizePolicy)
from PyQt6.QtCore import Qt, pyqtSignal, QObject, QSize, QUrl
from PyQt6.QtGui import QPixmap, QIcon, QAction, QDesktopServices, QFont, QPalette, QColor
from PyQt6.QtCore import QStandardPaths

# --- ESTILOS CSS MODERNOS ---
STYLESHEET = """
/* Tema Oscuro Moderno */
QMainWindow {
    background-color: #121212;
}
QWidget {
    background-color: transparent;
    color: #E0E0E0;
    font-family: "Segoe UI", "Ubuntu", sans-serif;
}
QFrame#ControlPanel {
    background-color: #1E1E1E;
    border-radius: 10px;
    border: 1px solid #2C2C2C;
}
QFrame#VideoCard {
    background-color: #1E1E1E;
    border-radius: 8px;
    border: 1px solid #333333;
}
QLabel {
    color: #FFFFFF;
}
QLabel#MetaLabel {
    color: #A0A0A0;
    font-size: 11px;
}
QLabel#StatusLabel {
    color: #00BFA5;
    font-size: 11px;
    font-weight: bold;
}
/* Botones Principales */
QPushButton#MainBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2196F3, stop:1 #1976D2);
    color: white;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 13px;
    border: none;
}
QPushButton#MainBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #21A0F3, stop:1 #1A80E2);
}
QPushButton#AddBtn {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #00C853, stop:1 #00E676);
    color: white;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 13px;
    border: none;
}
/* Campos de Entrada */
QLineEdit {
    background-color: #2C2C2C;
    color: white;
    border: 1px solid #3E3E3E;
    border-radius: 5px;
    padding: 8px;
    font-size: 13px;
}
QLineEdit:focus {
    border: 1px solid #2196F3;
}
/* Comboboxes */
QComboBox {
    background-color: #2C2C2C;
    color: white;
    border: 1px solid #3E3E3E;
    border-radius: 5px;
    padding: 5px;
    min-width: 100px;
}
QComboBox:hover {
    border: 1px solid #2196F3;
}
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox QAbstractItemView {
    background-color: #2C2C2C;
    color: white;
    selection-background-color: #2196F3;
    border: 1px solid #3E3E3E;
}
/* Barra de Progreso */
QProgressBar {
    border: none;
    border-radius: 4px;
    background-color: #333333;
    height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #2196F3, stop:1 #00E5FF);
    border-radius: 4px;
}
/* Scroll */
QScrollArea {
    border: none;
}
QScrollBar:vertical {
    background: #1E1E1E;
    width: 12px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #3E3E3E;
    min-height: 20px;
    border-radius: 6px;
}
/* Botones de Acción (Carpetas/Menu) */
QPushButton#ActionBtn {
    background-color: transparent;
    color: #A0A0A0;
    border: 1px solid transparent;
    border-radius: 4px;
    font-size: 16px;
}
QPushButton#ActionBtn:hover {
    background-color: #333333;
    color: white;
}
"""

# --- Señales para la GUI ---
class WorkerSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    info_ready = pyqtSignal(object)
    progress = pyqtSignal(object, int, str)
    thumbnail_ready = pyqtSignal(object, object)

# --- Worker para obtener información y miniatura ---
class InfoWorker(threading.Thread):
    def __init__(self, url, signals, item_widget):
        super().__init__()
        self.url = url
        self.signals = signals
        self.item_widget = item_widget

    def run(self):
        try:
            ydl_opts = {'quiet': True, 'no_warnings': True, 'extract_flat': False}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(self.url, download=False)

            self.item_widget.video_info = info
            self.item_widget.url = self.url

            thumbnail_url = info.get('thumbnail')
            if not thumbnail_url:
                thumbnails = info.get('thumbnails', [])
                if thumbnails:
                    thumbnail_url = thumbnails[-1]['url']

            if thumbnail_url:
                data = requests.get(thumbnail_url).content
                pixmap = QPixmap()
                pixmap.loadFromData(data)
                self.signals.thumbnail_ready.emit(self.item_widget, pixmap)

            self.signals.info_ready.emit(self.item_widget)

        except Exception as e:
            self.signals.error.emit(f"Error al analizar URL: {str(e)}")

# --- Worker de Descarga ---
class DownloadWorker(threading.Thread):
    def __init__(self, item_widget, signals):
        super().__init__()
        self.item_widget = item_widget
        self.signals = signals
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            self.item_widget.status = "downloading"
            fmt = self.item_widget.format_selection

            ydl_opts = {
                'format': fmt,
                'outtmpl': os.path.join(self.item_widget.save_path, '%(title)s.%(ext)s'),
                'progress_hooks': [self.hook],
                'quiet': True,
                'no_warnings': True,
                'merge_output_format': self.item_widget.audio_format.lower()
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.item_widget.url])

            if not self._stop_event.is_set():
                self.item_widget.status = "completed"
                self.signals.finished.emit(self.item_widget)

        except Exception as e:
            if not self._stop_event.is_set():
                self.signals.error.emit(f"Error en descarga: {str(e)}")

    def hook(self, d):
        if self._stop_event.is_set():
            raise Exception("Descarga detenida por el usuario")

        if d['status'] == 'downloading':
            percent = d.get('_percent_str', '0%')
            speed = d.get('_speed_str', 'N/A')
            eta = d.get('_eta_str', 'N/A')
            try:
                p_val = int(float(percent.replace('%','')))
            except:
                p_val = 0

            text = f"{percent} - {speed} - ETA: {eta}"
            self.signals.progress.emit(self.item_widget, p_val, text)

# --- Widget Individual de Video (Card) ---
class VideoCardWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoCard") # Para CSS
        self.setMinimumHeight(110)
        self.video_info = None
        self.url = None
        self.worker = None
        self.status = "pending"
        self.format_selection = "best"
        self.save_path = os.path.expanduser("~")
        self.audio_format = "mp4"
        self.init_ui()

    def init_ui(self):
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(15, 10, 15, 10)

        # 1. Miniatura
        self.thumb_label = QLabel()
        self.thumb_label.setFixedSize(160, 90)
        self.thumb_label.setStyleSheet("background-color: #333; border-radius: 4px;")
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_label.setText("...")
        main_layout.addWidget(self.thumb_label)

        # 2. Info y Progreso
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)

        self.title_label = QLabel("Cargando título...")
        self.title_label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.title_label.setWordWrap(True)

        self.meta_label = QLabel("...")
        self.meta_label.setObjectName("MetaLabel")

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(6)

        self.status_label = QLabel("Analizando...")
        self.status_label.setObjectName("StatusLabel")

        info_layout.addWidget(self.title_label)
        info_layout.addWidget(self.meta_label)
        info_layout.addWidget(self.progress_bar)
        info_layout.addWidget(self.status_label)

        main_layout.addLayout(info_layout, stretch=1)

        # 3. Botones de Acción
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(2)

        self.btn_folder = QPushButton("📁")
        self.btn_folder.setObjectName("ActionBtn")
        self.btn_folder.setFixedSize(40, 40)
        self.btn_folder.setToolTip("Abrir carpeta de destino")
        self.btn_folder.clicked.connect(self.open_folder)

        self.btn_menu = QPushButton("⋮")
        self.btn_menu.setObjectName("ActionBtn")
        self.btn_menu.setFixedSize(40, 40)
        self.btn_menu.clicked.connect(self.show_menu)

        btn_layout.addWidget(self.btn_folder)
        btn_layout.addWidget(self.btn_menu)
        btn_layout.addStretch()

        main_layout.addLayout(btn_layout)
        self.setLayout(main_layout)

    def update_meta(self):
        if self.video_info:
            title = self.video_info.get('title', 'Sin título')
            uploader = self.video_info.get('uploader', 'Desconocido')
            upload_date = self.video_info.get('upload_date', 'N/A')
            if upload_date != 'N/A':
                try:
                    dt = datetime.strptime(upload_date, "%Y%m%d")
                    upload_date = dt.strftime("%d/%m/%Y")
                except:
                    pass

            filesize = self.video_info.get('filesize') or self.video_info.get('filesize_approx', 0)
            size_str = f"{filesize / (1024*1024):.1f} MB" if filesize else "Calculando..."

            res = self.video_info.get('resolution', 'N/A')
            fps = self.video_info.get('fps', 'N/A')

            self.title_label.setText(title)
            self.meta_label.setText(f"👤 {uploader} | 📅 {upload_date} | 💾 {size_str} | 🖥️ {res} | 🎞️ {fps}fps")

    def open_folder(self):
        path = self.save_path
        if os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def show_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet("QMenu { background-color: #2C2C2C; color: white; border: 1px solid #444; } QMenu::item:selected { background-color: #2196F3; }")

        act_del_list = menu.addAction("❌ Eliminar de la lista")
        act_del_file = menu.addAction("🗑️ Eliminar archivo")

        action = menu.exec(self.btn_menu.mapToGlobal(self.btn_menu.rect().bottomLeft()))

        parent_window = self.parent().parent().parent()
        if action == act_del_list:
            parent_window.remove_video_item(self)
        elif action == act_del_file:
            # Lógica futura
            QMessageBox.information(self, "Info", "Borrado de disco no implementado en este demo.")

# --- Ventana Principal ---
class MediaMasterApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MediaMaster Pro")
        self.resize(950, 750)
        self.setStyleSheet(STYLESHEET) # Aplicar tema oscuro
        self.video_items = []
        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(15)

        # --- Panel Superior (Controles) ---
        controls_frame = QFrame()
        controls_frame.setObjectName("ControlPanel") # Para CSS
        controls_layout = QVBoxLayout(controls_frame)
        controls_layout.setSpacing(10)

        # Fila 1: URL y Pegar
        row1 = QHBoxLayout()
        self.input_url = QLineEdit()
        self.input_url.setPlaceholderText("Pega el enlace aquí o pulsa 'Pegar Enlace'...")
        self.input_url.setMinimumHeight(40)

        self.btn_paste = QPushButton("📋 Pegar Enlace")
        self.btn_paste.setObjectName("MainBtn")
        self.btn_paste.setMinimumHeight(40)
        self.btn_paste.setFixedWidth(140)
        self.btn_paste.clicked.connect(self.paste_link)

        row1.addWidget(self.input_url)
        row1.addWidget(self.btn_paste)
        controls_layout.addLayout(row1)

        # Fila 2: Calidad, FPS, Codecs
        row2 = QHBoxLayout()
        row2.setSpacing(10)

        # Configuración de Dropdowns con estilo
        def create_combo(items, width=120):
            c = QComboBox()
            c.addItems(items)
            c.setFixedWidth(width)
            return c

        row2.addWidget(QLabel("Calidad:"))
        self.combo_quality = create_combo(["Mejor", "UHD 8K", "HD 4K", "HQ 2K", "1080P", "720P", "480P", "360P"], 100)
        row2.addWidget(self.combo_quality)

        row2.addWidget(QLabel("FPS:"))
        self.combo_fps = create_combo(["Auto", "60", "50", "30", "25"], 80)
        row2.addWidget(self.combo_fps)

        row2.addWidget(QLabel("Codec:"))
        self.combo_codec = create_combo(["Auto", "H264", "H265", "AV01"], 80)
        row2.addWidget(self.combo_codec)

        row2.addWidget(QLabel("Formato:"))
        self.combo_format = create_combo(["MP4", "MKV", "WEBM"], 80)
        row2.addWidget(self.combo_format)

        controls_layout.addLayout(row2)

        # Fila 3: Guardar y Añadir
        row3 = QHBoxLayout()

        row3.addWidget(QLabel("Guardar en:"))
        self.combo_save = create_combo(["Videos", "Descargas", "Documentos", "Navegar..."], 120)
        row3.addWidget(self.combo_save)

        row3.addStretch() # Empuja el botón a la derecha

        self.btn_add = QPushButton("➕ AÑADIR A LISTA")
        self.btn_add.setObjectName("AddBtn") # Estilo verde
        self.btn_add.setMinimumHeight(40)
        self.btn_add.setFixedWidth(160)
        self.btn_add.clicked.connect(self.add_video_to_list)
        row3.addWidget(self.btn_add)

        controls_layout.addLayout(row3)
        main_layout.addWidget(controls_frame)

        # --- Lista de Videos (Scroll) ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_layout.setSpacing(8)

        self.scroll_area.setWidget(self.list_container)
        main_layout.addWidget(self.scroll_area)

        central_widget.setLayout(main_layout)

        # Señales
        self.signals = WorkerSignals()
        self.signals.info_ready.connect(self.on_info_ready)
        self.signals.thumbnail_ready.connect(self.on_thumbnail_ready)
        self.signals.progress.connect(self.update_progress)
        self.signals.finished.connect(self.on_download_finished)
        self.signals.error.connect(self.show_error)

        self.combo_save.currentTextChanged.connect(self.handle_save_path_change)

    def paste_link(self):
        text = pyperclip.paste()
        if text and "http" in text:
            self.input_url.setText(text)
            self.add_video_to_list()
        else:
            QMessageBox.warning(self, "Portapapeles", "No se encontró un enlace válido.")

    def get_save_path(self):
        text = self.combo_save.currentText()
        if text == "Videos":
            return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
        elif text == "Descargas":
            return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        elif text == "Documentos":
            return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        elif text == "Navegar...":
            folder = QFileDialog.getExistingDirectory(self, "Seleccionar Carpeta")
            return folder if folder else os.path.expanduser("~")
        return os.path.expanduser("~")

    def handle_save_path_change(self, text):
        if text == "Navegar...":
            self.get_save_path()

    def build_format_string(self):
        q = self.combo_quality.currentText()
        # Mapeo simplificado
        res_map = {
            "UHD 8K": "bestvideo[height<=4320]", "HD 4K": "bestvideo[height<=2160]",
            "HQ 2K": "bestvideo[height<=1440]", "1080P": "bestvideo[height<=1080]",
            "720P": "bestvideo[height<=720]", "480P": "bestvideo[height<=480]", "360P": "bestvideo[height<=360]"
        }
        video_part = res_map.get(q, "bestvideo")
        return f"{video_part}+bestaudio/best"

    def add_video_to_list(self):
        url = self.input_url.text().strip()
        if not url:
            return

        card = VideoCardWidget()
        card.save_path = self.get_save_path()
        card.format_selection = self.build_format_string()
        card.audio_format = self.combo_format.currentText()

        self.list_layout.addWidget(card)
        self.video_items.append(card)

        self.input_url.clear()

        worker = InfoWorker(url, self.signals, card)
        worker.start()

    def on_info_ready(self, item):
        item.update_meta()
        item.status_label.setText("▶️ Iniciando descarga...")
        self.start_download(item)

    def on_thumbnail_ready(self, item, pixmap):
        item.thumb_label.setPixmap(pixmap.scaled(160, 90, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))

    def start_download(self, item):
        if item.status == "downloading":
            return
        item.status = "downloading"
        worker = DownloadWorker(item, self.signals)
        item.worker = worker
        worker.start()

    def update_progress(self, item, percent, text):
        item.progress_bar.setValue(percent)
        item.status_label.setText(text)

    def on_download_finished(self, item):
        item.progress_bar.setValue(100)
        item.status_label.setText("✅ Descarga completada")
        QMessageBox.information(self, "Éxito", f"Descarga completada:\n{item.title_label.text()}")

    def remove_video_item(self, item):
        if item.worker and item.worker.is_alive():
            item.worker.stop()
        self.list_layout.removeWidget(item)
        self.video_items.remove(item)
        item.deleteLater()

    def show_error(self, msg):
        QMessageBox.critical(self, "Error", msg)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    # Forzar estilo fusion para mejor renderizado del CSS
    app.setStyle("Fusion")
    window = MediaMasterApp()
    window.show()
    sys.exit(app.exec())
