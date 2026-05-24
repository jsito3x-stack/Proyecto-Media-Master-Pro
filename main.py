# main.py
import sys
import os
import logging
from datetime import datetime

from PyQt6.QtWidgets import (QApplication, QMainWindow, QTabWidget, QTextEdit,
                             QVBoxLayout, QHBoxLayout, QWidget, QPushButton, QLabel)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor, QFont

# Importamos tus módulos
import styles
from downloader import DownloaderWidget
from translator import TranslatorWidget
from video_enhancer import VideoEnhancerWidget

# --- CONFIGURACIÓN GLOBAL DE LOGS ---
log_path = os.path.join(os.path.dirname(__file__), 'mediamaster.log')
logging.basicConfig(
    level=logging.DEBUG,
    filename=log_path,
    filemode='w',
    format='%(asctime)s - [%(levelname)s] - %(message)s',
    encoding='utf-8',
    force=True
)
logging.getLogger().setLevel(logging.DEBUG)

class LogWidget(QWidget):
    """Pestaña de Consola para monitorizar errores y actividad en tiempo real"""
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)

        # Título de la sección
        self.label = QLabel("📋 Registro de Actividad del Sistema")
        self.label.setObjectName("LogTitle")
        layout.addWidget(self.label)

        # 1. Pantalla de texto (Estilo Terminal)
        self.log_display = QTextEdit()
        self.log_display.setReadOnly(True)
        self.log_display.setObjectName("LogConsole")
        layout.addWidget(self.log_display)

        # 2. Botones de Control Inferiores
        controls = QHBoxLayout()
        controls.setContentsMargins(0, 10, 0, 0)

        self.btn_refresh = QPushButton("🔄 Actualizar Registro")
        self.btn_refresh.setObjectName("LogRefreshBtn")
        self.btn_refresh.setMinimumHeight(45)
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.clicked.connect(self.refresh_logs)

        self.btn_clear = QPushButton("🗑️ Limpiar Historial")
        self.btn_clear.setObjectName("LogClearBtn")
        self.btn_clear.setMinimumHeight(45)
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.clicked.connect(self.clear_log_file)

        controls.addWidget(self.btn_refresh, 1)
        controls.addSpacing(20)
        controls.addWidget(self.btn_clear, 1)

        layout.addLayout(controls)
        self.setLayout(layout)
        self.refresh_logs()

    def refresh_logs(self):
        try:
            if os.path.exists(log_path):
                with open(log_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    self.log_display.setText("".join(lines[-500:]))
                    self.log_display.moveCursor(QTextCursor.MoveOperation.End)
            else:
                self.log_display.setText("Iniciando sistema de registro...")
        except Exception as e:
            self.log_display.setText(f"Error al leer el archivo de logs: {e}")

    def clear_log_file(self):
        try:
            with open(log_path, 'w', encoding='utf-8') as f:
                f.write(f"--- Historial limpiado el {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---\n")
            logging.info("El usuario ha limpiado el historial de registros.")
            self.refresh_logs()
        except Exception as e:
            logging.error(f"No se pudo borrar el archivo de logs: {e}")

class MediaMasterApp(QMainWindow):
    def __init__(self):
        super().__init__()
        logging.info("Iniciando MediaMaster Pro...")

        self.setWindowTitle("MediaMaster Pro")
        self.setMinimumSize(1100, 1000)
        self.resize(1360, 940)

        # Crear el contenedor de pestañas
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True) # Hace las pestañas más modernas

        # Instanciar tus Widgets
        self.downloader = DownloaderWidget()
        self.translator = TranslatorWidget()
        self.enhancer = VideoEnhancerWidget()
        self.log_view = LogWidget()

        # Añadir pestañas
        self.tabs.addTab(self.downloader, "📥 Descargador Universal")
        self.tabs.addTab(self.translator, "🗣️ Doblaje y Traducción")
        self.tabs.addTab(self.enhancer, "🎛️ Mejora de Video")
        self.tabs.addTab(self.log_view, "📋 Registro de Sistema")

        # Refresco automático al cambiar de pestaña
        self.tabs.currentChanged.connect(self.on_tab_change)

        self.setCentralWidget(self.tabs)
        logging.info("Interfaz cargada correctamente.")

    def on_tab_change(self, index):
        if index == 3:
            self.log_view.refresh_logs()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    if hasattr(styles, 'STYLESHEET'):
        app.setStyleSheet(styles.STYLESHEET)

    # Ajustar fuente global ligeramente para Ubuntu
    font = QFont("Segoe UI", 11)
    app.setFont(font)

    try:
        window = MediaMasterApp()
        window.show()
        logging.info("Aplicación visible y lista para el usuario.")
        sys.exit(app.exec())
    except Exception as e:
        logging.critical(f"FALLO FATAL: {e}", exc_info=True)
        sys.exit(1)



