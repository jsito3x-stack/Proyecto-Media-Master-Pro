# translator.py
import os
import threading
import subprocess
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QComboBox, QFileDialog, QMessageBox, QPlainTextEdit, QFrame)
from PyQt6.QtCore import Qt, pyqtSignal, QObject
import whisper

# Nota: Necesitas instalar: pip install openai-whisper edge-tts (ya instalados)

class TransSignals(QObject):
    log = pyqtSignal(str)
    error = pyqtSignal(str)
    done = pyqtSignal()

class TransWorker(threading.Thread):
    def __init__(self, video, lang, voice, signals):
        super().__init__()
        self.video = video
        self.lang = lang
        self.voice = voice
        self.signals = signals

    def run(self):
        try:
            self.signals.log.emit("1. Extrayendo audio...")
            audio_wav = "temp_audio.wav"
            subprocess.run(['ffmpeg', '-y', '-i', self.video, '-vn', '-acodec', 'pcm_s16le', audio_wav],
                           check=True, capture_output=True)

            self.signals.log.emit("2. Cargando modelo de IA (esto puede tardar)...")
            model = whisper.load_model("base")

            self.signals.log.emit("3. Transcribiendo...")
            res = model.transcribe(audio_wav)
            text = res["text"]

            self.signals.log.emit(f"Texto detectado: {text[:50]}...")

            self.signals.log.emit("4. Generando voz...")
            # Lógica simplificada de traducción (usando Google Translate via código anterior si es necesario,
            # aquí simulamos que el texto ya está traducido o usamos un traductor simple)
            # Por simplicidad en este archivo, usaremos Edge-TTS para leer el texto original o traducido.
            # Supongamos que queremos traducirlo antes:
            from deep_translator import GoogleTranslator
            translated = GoogleTranslator(source='auto', target=self.lang).translate(text)

            self.signals.log.emit(f"Traducción: {translated[:50]}...")

            voice_map = {'es-Masculino': 'es-ES-AlvaroNeural', 'es-Femenino': 'es-ES-ElviraNeural',
                         'en-Masculino': 'en-US-GuyNeural', 'en-Femenino': 'en-US-JennyNeural'}
            v = voice_map.get(f"{self.lang}-{self.voice}", "en-US-GuyNeural")

            out_audio = "temp_dub.mp3"
            subprocess.run(
                ['edge-tts', '--text', translated, '--voice', v, '--write-media', out_audio],
                check=True,
                capture_output=True,
                text=True
            )

            self.signals.log.emit("5. Uniendo audio al video...")
            out_video = os.path.join(os.path.dirname(self.video), "video_doblado.mp4")
            subprocess.run(['ffmpeg', '-y', '-i', self.video, '-i', out_audio,
                           '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', out_video],
                           check=True, capture_output=True)

            if os.path.exists(audio_wav): os.remove(audio_wav)
            if os.path.exists(out_audio): os.remove(out_audio)

            self.signals.log.emit(f"¡Listo! Guardado en: {out_video}")
            self.signals.done.emit()

        except Exception as e:
            self.signals.error.emit(str(e))

class TranslatorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.signals = TransSignals()
        self.signals.log.connect(self.add_log)
        self.signals.error.connect(lambda m: QMessageBox.critical(self, "Error", m))
        self.signals.done.connect(lambda: QMessageBox.information(self, "Info", "Proceso completado"))
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)

        # Panel
        panel = QFrame()
        panel.setObjectName("MainPanel")
        p_layout = QVBoxLayout()
        p_layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Doblaje y Traducción con IA")
        title.setObjectName("TitleApp")
        desc = QLabel("Extrae el audio, lo transcribe, traduce y genera una nueva voz.")
        desc.setObjectName("DescApp")
        p_layout.addWidget(title)
        p_layout.addWidget(desc)

        # Controles
        row1 = QHBoxLayout()
        self.lbl_file = QLabel("Ningún video seleccionado")
        btn_file = QPushButton("📂 Cargar Video")
        btn_file.setObjectName("MainBtn")
        btn_file.clicked.connect(self.load_file)
        row1.addWidget(self.lbl_file)
        row1.addWidget(btn_file)
        p_layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.combo_lang = QComboBox()
        self.combo_lang.addItems(["Español (es)", "Inglés (en)", "Francés (fr)", "Alemán (de)"])
        self.combo_voice = QComboBox()
        self.combo_voice.addItems(["Masculino", "Femenino"])
        btn_start = QPushButton("🎙️ INICIAR DOBLAJE")
        btn_start.setObjectName("AddBtn")
        btn_start.clicked.connect(self.start_process)
        row2.addWidget(QLabel("Idioma:"))
        row2.addWidget(self.combo_lang)
        row2.addWidget(QLabel("Voz:"))
        row2.addWidget(self.combo_voice)
        row2.addStretch()
        row2.addWidget(btn_start)
        p_layout.addLayout(row2)

        panel.setLayout(p_layout)
        layout.addWidget(panel)

        # Log
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background-color: #0f2027; color: #00d2d3; border-radius: 8px; padding: 10px;")
        layout.addWidget(self.log_text)

        self.setLayout(layout)

    def load_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "Abrir Video", "", "Videos (*.mp4 *.mkv)")
        if f:
            self.video_file = f
            self.lbl_file.setText(os.path.basename(f))

    def add_log(self, text):
        self.log_text.appendPlainText(text)

    def start_process(self):
        if not hasattr(self, 'video_file'):
            QMessageBox.warning(self, "Error", "Selecciona un video primero.")
            return
        lang_code = self.combo_lang.currentText().split('(')[1].replace(')', '')
        voice_type = self.combo_voice.currentText()
        TransWorker(self.video_file, lang_code, voice_type, self.signals).start()
