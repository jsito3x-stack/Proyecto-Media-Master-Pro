# downloader.py
import os
import time
import re
import subprocess
import requests
import logging
import yt_dlp
import threading
from datetime import datetime
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
                             QPushButton, QComboBox, QProgressBar, QFileDialog,
                             QMessageBox, QScrollArea, QFrame, QMenu, QSizePolicy, QApplication)
from PyQt6.QtCore import Qt, pyqtSignal, QObject, QUrl
from PyQt6.QtGui import QPixmap, QDesktopServices, QFont
from PyQt6.QtCore import QStandardPaths

# --- CONFIGURACIÓN DEL NAVEGADOR PARA COOKIES ---
# Pon None para descargas normales (recomendado para probar primero)
# Pon 'firefox' o 'chrome' solo si el video es PRIVADO o restringido.
BROWSER_TYPE = None
# ---------------------

class WorkerSignals(QObject):
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    info_ready = pyqtSignal(object)
    progress = pyqtSignal(object, int, str)
    thumbnail_ready = pyqtSignal(object, object)

# --- WORKER DE ANÁLISIS (VERSIÓN DEPURACIÓN) ---
class InfoWorker(threading.Thread):
    def __init__(self, url, signals, item_widget):
        super().__init__()
        self.url = url
        self.signals = signals
        self.item_widget = item_widget

    def run(self):
        try:
            logging.info(f"🔍 Analizando URL: {self.url}")

            ydl_opts = {
                'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
                'quiet': True,
                'no_warnings': False,
                'extract_flat': True,
                'noplaylist': True,
                'nocheckcertificate': True,
                'remote_components': ['ejs:github'],
                'js_runtimes': {'deno': {}, 'node': {}},
                'prefer_free_formats': False,
                'cookiefile': None,
                'cookiesfrombrowser': (BROWSER_TYPE,) if BROWSER_TYPE else None
            }

            logging.info(f"🌐 Usando navegador para cookies: {BROWSER_TYPE}")

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                logging.info("📡 Extrayendo información de los servidores de YouTube...")
                info = ydl.extract_info(self.url, download=False)

            formats = info.get('formats', [])
            logging.info(f"📊 Formatos totales encontrados: {len(formats)}")

            video_formats = [f for f in formats if f.get('vcodec') != 'none' and f.get('height')]
            logging.info(f"🎬 Formatos de video válidos: {len(video_formats)}")

            for f in video_formats[:5]:
                logging.debug(f"   - ID: {f['format_id']} | Res: {f.get('height')}p | Ext: {f['ext']} | Codec: {f.get('vcodec')}")

            if not video_formats:
                logging.warning("⚠️ No se encontraron formatos de video. ¿Es un video privado o solo audio?")

            self.item_widget.video_info = info
            self.item_widget.url = self.url

            thumb = info.get('thumbnail')
            if thumb:
                try:
                    data = requests.get(thumb).content
                    pix = QPixmap()
                    pix.loadFromData(data)
                    self.signals.thumbnail_ready.emit(self.item_widget, pix)
                except Exception as e:
                    logging.warning(f"🖼️ No se pudo cargar la miniatura: {e}")

            self.signals.info_ready.emit(self.item_widget)

        except Exception as e:
            logging.error(f"❌ Error crítico analizando URL: {e}", exc_info=True)
            self.signals.error.emit(f"Error analizando URL: {str(e)}")


# --- WORKER DE DESCARGA (Decisión Inteligente) ---
class DownloadWorker(threading.Thread):
    def __init__(self, item, signals):
        super().__init__()
        self.item = item
        self.signals = signals
        self._stop = threading.Event()

    def stop(self): self._stop.set()

    def run(self):
            try:
                info = self.item.video_info
                if not info:
                    raise Exception("No hay información del video para procesar.")

                logging.info(f"📥 Iniciando proceso para: {info.get('title', 'Sin título')}")
                self.signals.progress.emit(self.item, 0, "🔍 Analizando formatos disponibles...")

                available_formats = info.get('formats', [])
                duration = info.get('duration')

                valid_formats = [f for f in available_formats if f.get('vcodec') != 'none' and f.get('height')]
                if not valid_formats:
                    valid_formats = [f for f in available_formats if f.get('acodec') != 'none']

                # --- RESTAURACIÓN DE LÓGICA COMPLETA ---
                user_res = self.item.target_res_label
                user_codec = self.item.force_codec
                user_fps_pref = self.item.target_fps
                target_height = int(user_res.replace('P', '').replace('K', '000')) if user_res not in ["Mejor", "Auto"] else 99999

                target_fps_val = 99999
                if "60" in user_fps_pref: target_fps_val = 60
                elif "50" in user_fps_pref: target_fps_val = 50
                elif "30" in user_fps_pref: target_fps_val = 30
                elif "25" in user_fps_pref: target_fps_val = 25

                best_candidate = None
                exact_match = False

                # Ordenar por calidad
                valid_formats.sort(key=lambda x: (x.get('height', 0) or 0, x.get('fps', 0) or 0, x.get('vbr', 0) or 0), reverse=True)

                # A. Buscar coincidencia exacta (Resolución + Codec + FPS)
                if user_codec != "Auto":
                    for f in valid_formats:
                        h = f.get('height', 0) or 0
                        fps = f.get('fps', 0) or 0
                        c = f.get('vcodec', '').lower()
                        codec_match = (user_codec == "H264" and ('avc' in c or '264' in c)) or \
                                    (user_codec == "H265" and ('hevc' in c or '265' in c))
                        if h <= target_height and codec_match and fps <= target_fps_val:
                            best_candidate = f
                            exact_match = True
                            break

                # B. Buscar por Resolución + FPS (si no hubo codec exacto)
                if not best_candidate:
                    for f in valid_formats:
                        h = f.get('height', 0) or 0
                        fps = f.get('fps', 0) or 0
                        if h <= target_height and fps <= target_fps_val:
                            best_candidate = f
                            break

                if not best_candidate and valid_formats:
                    best_candidate = valid_formats[0]

                if not best_candidate:
                    raise Exception("No se encontraron formatos compatibles.")

                det_h = best_candidate.get('height', '?')
                det_ext = best_candidate.get('ext', '?')
                det_fps = best_candidate.get('fps', '?')

                logging.info(f"🎯 Formato seleccionado: {det_h}p {det_ext} @ {det_fps}fps (ID: {best_candidate.get('format_id')})")
                self.signals.progress.emit(self.item, 5, f"📺 Detectado: {det_h}p {det_ext} @ {det_fps}fps")
                time.sleep(1.5)

                # Check conversión
                target_ext = self.item.audio_fmt.lower()
                needs_conversion = False
                if user_res != "Mejor" and (best_candidate.get('height', 0) > target_height): needs_conversion = True
                if best_candidate.get('ext') != target_ext: needs_conversion = True
                if user_codec != "Auto" and not exact_match: needs_conversion = True

                if needs_conversion:
                    logging.info(f"⚙️ Objetivo: {user_res} {target_ext}. Transcodificación necesaria.")
                    self.download_and_convert(best_candidate, target_ext, user_codec, duration)
                else:
                    logging.info("🚀 Coincidencia perfecta. Descarga directa rápida.")
                    self.download_direct(best_candidate, duration)

            except Exception as e:
                logging.error(f"❌ Fallo en selección: {e}", exc_info=True)
                self.signals.error.emit(str(e))



    def download_direct(self, format_info, duration):
        selected_id = format_info.get('format_id')
        # Intentamos descargar la combinación elegida + el mejor audio disponible
        # Si falla la combinación, baja el mejor archivo único (best)
        fmt_str = f"{selected_id}+bestaudio/best"

        logging.info(f"🚀 Iniciando descarga directa (ID: {selected_id})")

        ydl_opts = {
            'format': fmt_str,
            'outtmpl': os.path.join(self.item.save_path, '%(title)s.%(ext)s'),
            'quiet': True,
            'no_warnings': False,
            'noplaylist': True,

            # --- SOPORTE ANTI-BLOQUEO Y VELOCIDAD ---
            'remote_components': ['ejs:github'],
            'js_runtimes': {'deno': {}, 'node': {}},

            # --- COOKIES Y NAVEGADOR ---
            'cookiesfrombrowser': (BROWSER_TYPE,) if BROWSER_TYPE else None,

            # --- PROGRESO Y UNIÓN ---
            'progress_hooks': [self.hook_download],
            'merge_output_format': 'mp4' if self.item.audio_fmt.lower() == 'mp4' else None,

            # Evitar errores de certificados en algunos sistemas
            'nocheckcertificate': True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                logging.info(f"📡 Conectando con los servidores para descargar: {self.item.url}")
                ydl.download([self.item.url])

            logging.info(f"✅ Descarga finalizada con éxito: {self.item.url}")
            self.signals.finished.emit(self.item)

        except Exception as e:
            logging.error(f"❌ Error en la descarga directa: {e}", exc_info=True)
            self.signals.error.emit(f"Error en la descarga: {str(e)}")


    def download_and_convert(self, format_info, target_ext, target_codec, duration):
        # 1. Configuración de nombres temporales
        temp_name = '%(title)s_temp.%(ext)s'
        selected_id = format_info.get('format_id')
        fmt_str = f"{selected_id}+bestaudio/best"

        logging.info(f"⚙️ Iniciando descarga temporal para conversión posterior (ID: {selected_id})")

        # 2. Opciones de yt-dlp con soporte de velocidad y JS
        ydl_opts = {
            'format': fmt_str,
            'outtmpl': os.path.join(self.item.save_path, temp_name),
            'quiet': True,
            'no_warnings': False,
            'noplaylist': True,

            # --- SOPORTE ANTI-BLOQUEO Y VELOCIDAD (Crítico) ---
            'remote_components': ['ejs:github'],
            'js_runtimes': {'deno': {}, 'node': {}},

            # --- COOKIES Y SEGURIDAD ---
            'cookiesfrombrowser': (BROWSER_TYPE,) if BROWSER_TYPE else None,
            'nocheckcertificate': True,

            'progress_hooks': [self.hook_download]
        }

        try:
            # 3. Descarga del archivo base
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                logging.info(f"📡 Descargando archivos base desde: {self.item.url}")
                info = ydl.extract_info(self.item.url, download=True)
                temp_path = ydl.prepare_filename(info)

            # 4. Preparar ruta final (quitando el '_temp')
            # Usamos os.path.splitext para manejar correctamente las extensiones
            base_path = temp_path.replace(f"_temp.{info['ext']}", "")
            final_path = f"{base_path}.{target_ext}"

            logging.info(f"🔄 Archivo base listo: {os.path.basename(temp_path)}")
            logging.info(f"🛠️ Pasando a fase de transcodificación FFmpeg...")

            # 5. Ejecutar la conversión con el método que ya corregimos
            self.run_ffmpeg_conversion(temp_path, final_path, target_ext, target_codec, duration)

            # 6. Limpieza: Borrar el archivo temporal si la conversión tuvo éxito
            if os.path.exists(temp_path):
                os.remove(temp_path)
                logging.debug(f"🗑️ Archivo temporal eliminado: {os.path.basename(temp_path)}")

            self.item.final_file = final_path
            logging.info(f"✨ Proceso completo: {os.path.basename(final_path)}")
            self.signals.finished.emit(self.item)

        except Exception as e:
            logging.error(f"❌ Error en download_and_convert: {e}", exc_info=True)
            self.signals.error.emit(f"Error en la conversión: {str(e)}")


    def hook_download(self, d):
        if self._stop.is_set(): raise Exception("Detenido")
        if d['status'] == 'downloading':
            p = d.get('_percent_str', '0%')
            s = d.get('_speed_str', 'N/A')
            try: v = int(float(p.replace('%','')))
            except: v = 0
            scaled_val = int(v * 0.45)
            self.signals.progress.emit(self.item, scaled_val, f"📥 Descargando: {p} - {s}")

    def run_ffmpeg_conversion(self, input_file, output_file, target_ext, codec, duration):
        try: # <--- AÑADIDO: Todo el código debe estar dentro de este try
            logging.info(f"🛠️ Iniciando FFmpeg: {os.path.basename(input_file)} -> {target_ext}")

            # 1. Configuración del comando base
            cmd = ['ffmpeg', '-y', '-i', input_file]

            # 2. Lógica de Audio (Extracción si se elige MP3, WAV o AAC)
            if target_ext in ['mp3', 'wav', 'aac']:
                if target_ext == 'mp3':
                    cmd.extend(['-acodec', 'libmp3lame', '-b:a', '192k'])
                elif target_ext == 'wav':
                    cmd.extend(['-acodec', 'pcm_s16le'])
                else:
                    cmd.extend(['-acodec', 'aac'])
                cmd.extend(['-vn']) # Eliminar pista de video
                logging.info(f"🎵 Modo: Extracción de audio ({target_ext})")

            # 3. Lógica de Video (H264, H265 o Copia Directa)
            else:
                if codec == "H264":
                    cmd.extend(['-c:v', 'libx264', '-preset', 'fast', '-c:a', 'aac'])
                elif codec == "H265":
                    cmd.extend(['-c:v', 'libx265', '-preset', 'fast', '-c:a', 'aac'])
                else:
                    if target_ext == 'mp4':
                        cmd.extend(['-c:v', 'libx264', '-preset', 'fast', '-c:a', 'aac'])
                    else:
                        cmd.extend(['-c', 'copy']) # Copia rápida si es posible
                logging.info(f"📺 Modo: Video ({target_ext}) con codec {codec}")

            # 4. Parámetros de progreso y salida
            cmd.extend(['-progress', 'pipe:1', output_file])

            logging.debug(f"💻 Ejecutando: {' '.join(cmd)}")

            # Lanzar el proceso
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1
            )

            # 5. Bucle de lectura de progreso para la interfaz
            while True:
                line = process.stdout.readline()
                if line == '' and process.poll() is not None:
                    break

                if "out_time_ms=" in line:
                    try:
                        parts = line.strip().split('=')
                        if len(parts) > 1:
                            us = int(parts[1])
                            sec = us / 1_000_000
                            if duration and duration > 0:
                                pct = int(50 + (sec / duration) * 50)
                                if pct > 100: pct = 100
                                self.signals.progress.emit(self.item, pct, f"⚙️ Procesando: {pct}%")
                    except Exception as e:
                        logging.debug(f"Error parseando progreso FFmpeg: {e}")

                if self._stop.is_set():
                    process.terminate()
                    logging.warning("🛑 Proceso FFmpeg cancelado por el usuario.")
                    raise Exception("Detenido por el usuario")

            process.wait()

            # 6. Verificación final
            if process.poll() == 0:
                logging.info(f"✅ Conversión finalizada con éxito: {os.path.basename(output_file)}")
            else:
                logging.error(f"❌ FFmpeg terminó con error (Código: {process.poll()})")
                raise Exception("FFmpeg falló al procesar el archivo.")

        except Exception as e: # <--- ALINEADO: Ahora está a la misma altura que el try
            logging.error(f"❌ Fallo en el proceso de descarga/conversión: {e}", exc_info=True)
            self.signals.error.emit(str(e))


# --- UI: Tarjeta de Video ---
class VideoCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("VideoCard")
        self.setMinimumHeight(120)
        self.video_info = None
        self.url = None
        self.worker = None
        self.status = "pending"
        self.target_res_label = "Mejor"
        self.target_fps = "Más alta" # <--- AÑADIR ESTO
        self.force_codec = "Auto"
        self.audio_fmt = "mp4"
        self.save_path = os.path.expanduser("~")
        self.final_file = None
        self.setup()

    def setup(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(15, 15, 15, 15)
        self.thumb = QLabel()
        self.thumb.setFixedSize(160, 90)
        self.thumb.setStyleSheet("background-color: #152238; border-radius: 4px;")
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.thumb)

        info_lay = QVBoxLayout()
        self.title_lbl = QLabel("Cargando...")
        self.title_lbl.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        self.title_lbl.setWordWrap(True)
        self.meta_lbl = QLabel("...")
        self.meta_lbl.setObjectName("MetaLabel")
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.status_lbl = QLabel("⏳ Esperando...")
        self.status_lbl.setObjectName("StatusLabel")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setMinimumHeight(40)

        info_lay.addWidget(self.title_lbl)
        info_lay.addWidget(self.meta_lbl)
        info_lay.addWidget(self.progress)
        info_lay.addWidget(self.status_lbl)
        layout.addLayout(info_lay, 1)

        btn_lay = QVBoxLayout()
        self.btn_folder = QPushButton("📁")
        self.btn_folder.setObjectName("ActionBtn")
        self.btn_folder.setFixedSize(40, 40)
        self.btn_folder.clicked.connect(self.open_folder)
        self.btn_menu = QPushButton("⋮")
        self.btn_menu.setObjectName("ActionBtn")
        self.btn_menu.setFixedSize(40, 40)
        self.btn_menu.clicked.connect(self.show_menu)
        btn_lay.addWidget(self.btn_folder)
        btn_lay.addWidget(self.btn_menu)
        layout.addLayout(btn_lay)
        self.setLayout(layout)

    def update_data(self):
        if self.video_info:
            t = self.video_info.get('title', 'Sin título')
            up = self.video_info.get('uploader', 'N/A')
            self.title_lbl.setText(t)
            self.meta_lbl.setText(f"👤 {up}")

    def open_folder(self):
        path = self.save_path
        if self.final_file and os.path.exists(self.final_file):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.final_file))
        elif os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def show_menu(self):
        m = QMenu(self)
        a1 = m.addAction("❌ Quitar de la lista")
        act = m.exec(self.btn_menu.mapToGlobal(self.btn_menu.rect().bottomLeft()))

        if act == a1:
            # Forma segura de encontrar el DownloaderWidget
            parent_widget = self.parent()
            while parent_widget:
                if isinstance(parent_widget, DownloaderWidget):
                    parent_widget.remove_item(self)
                    break
                parent_widget = parent_widget.parent()

# --- UI: Widget Principal ---
class DownloaderWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.signals = WorkerSignals()
        self.signals.info_ready.connect(self.on_info)
        self.signals.thumbnail_ready.connect(self.on_thumb)
        self.signals.progress.connect(self.on_prog)
        self.signals.finished.connect(self.on_done)
        self.signals.error.connect(lambda m: QMessageBox.critical(self, "Error", m))
        self.items = []
        self.custom_save_path = ""
        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Panel de Control
        panel = QFrame()
        panel.setObjectName("MainPanel")
        panel_layout = QVBoxLayout()
        panel_layout.setSpacing(15)
        panel_layout.setContentsMargins(20, 20, 20, 20)

        # Header
        header_layout = QVBoxLayout()
        title = QLabel("MediaMaster Pro")
        title.setObjectName("TitleApp")
        desc = QLabel("Descarga y convierte videos de YouTube, Dailymotion y más.")
        desc.setObjectName("DescApp")
        header_layout.addWidget(title)
        header_layout.addWidget(desc)
        panel_layout.addLayout(header_layout)

        # Fila 1: URL y Pegar
        row1 = QHBoxLayout()
        self.input_url = QLineEdit()
        self.input_url.setPlaceholderText("Pega aquí el enlace del video...")
        self.input_url.setMinimumHeight(40)
        btn_paste = QPushButton("📋 Pegar Enlace")
        btn_paste.setObjectName("MainBtn")
        btn_paste.setFixedWidth(140)
        btn_paste.setMinimumHeight(40)
        btn_paste.clicked.connect(self.paste_link)
        row1.addWidget(self.input_url)
        row1.addWidget(btn_paste)
        panel_layout.addLayout(row1)

        # Fila 2: Configuración (Corregido con FPS)
        row2 = QHBoxLayout()
        row2.setSpacing(10)

        # Helper para crear combos
        def make_combo(items, w=110):
            c = QComboBox()
            c.addItems(items)
            c.setFixedWidth(w)
            return c

        # 1. Calidad
        row2.addWidget(QLabel("Calidad Video:"))
        self.combo_res = make_combo(["Mejor", "8K", "4K", "2K", "1080P", "720P", "480P", "360P", "240P", "144P"])
        row2.addWidget(self.combo_res)

        # 2. Formato Audio
        row2.addWidget(QLabel("Formato Salida:"))
        self.combo_fmt = make_combo(["MP4", "MKV", "WEBM", "MP3", "WAV"], 100)
        row2.addWidget(self.combo_fmt)

        # 3. Codec
        row2.addWidget(QLabel("Codec:"))
        self.combo_codec = make_combo(["Auto", "H264", "H265", "AV01", "VP9"], 80)
        row2.addWidget(self.combo_codec)

        # 4. FPS (AÑADIDO DE NUEVO)
        row2.addWidget(QLabel("FPS:"))
        self.combo_fps = make_combo(["Más alta", "60fps", "50fps", "30fps", "25fps"], 90)
        row2.addWidget(self.combo_fps)

        panel_layout.addLayout(row2)

        # Fila 3: Guardar
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("Guardar en:"))
        self.combo_save = make_combo(["Videos", "Descargas", "Documentos", "📁 Elegir carpeta"], 130)
        self.combo_save.currentTextChanged.connect(self.on_save_option_changed)
        row3.addWidget(self.combo_save)

        self.lbl_save_path = QLabel()
        self.lbl_save_path.setObjectName("MetaLabel")
        self.lbl_save_path.setWordWrap(True)
        row3.addWidget(self.lbl_save_path, 1)

        row3.addStretch()

        btn_add = QPushButton("➕ AÑADIR A LISTA")
        btn_add.setObjectName("AddBtn")
        btn_add.setFixedSize(180, 45)
        btn_add.clicked.connect(self.add_video)
        row3.addWidget(btn_add)

        panel_layout.addLayout(row3)
        panel.setLayout(panel_layout)
        main_layout.addWidget(panel)

        # Lista de Videos
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.list_widget = QWidget()
        self.list_widget.setObjectName("ListContainer")
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_layout.setSpacing(10)
        scroll.setWidget(self.list_widget)
        main_layout.addWidget(scroll)

        self.setLayout(main_layout)
        self.update_save_path_label()

    def paste_link(self):
        txt = QApplication.clipboard().text()
        if "http" in txt:
            self.input_url.setText(txt)
            self.add_video()
        else:
            QMessageBox.warning(self, "Portapapeles", "No hay enlace válido.")

    def resolve_standard_path(self, txt):
        if txt == "Videos":
            return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
        if txt == "Descargas":
            return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        if txt == "Documentos":
            return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        return ""

    def get_path(self):
        txt = self.combo_save.currentText()
        if txt == "📁 Elegir carpeta":
            return self.custom_save_path or os.path.expanduser("~")

        path = self.resolve_standard_path(txt)
        return path or os.path.expanduser("~")

    def update_save_path_label(self):
        self.lbl_save_path.setText(self.get_path())

    def on_save_option_changed(self, txt):
        if txt == "📁 Elegir carpeta":
            initial_dir = self.custom_save_path or self.resolve_standard_path("Descargas") or os.path.expanduser("~")
            options = QFileDialog.Option.ShowDirsOnly
            selected_dir = QFileDialog.getExistingDirectory(self, "Selecciona la carpeta de destino", initial_dir, options=options)
            if selected_dir:
                self.custom_save_path = selected_dir
            else:
                fallback_text = "Descargas"
                self.combo_save.blockSignals(True)
                self.combo_save.setCurrentText(fallback_text)
                self.combo_save.blockSignals(False)
        self.update_save_path_label()

    def add_video(self):
        url = self.input_url.text().strip()
        if not url: return
        logging.info(f"🚀 Botón presionado. Intentando crear tarjeta para: {url}")
        card = VideoCard()
        card.save_path = self.get_path()
        card.target_res_label = self.combo_res.currentText()
        card.target_fps = self.combo_fps.currentText() # <--- AÑADIR ESTO
        card.force_codec = self.combo_codec.currentText()
        card.audio_fmt = self.combo_fmt.currentText()

        self.list_layout.addWidget(card)
        self.items.append(card)
        self.input_url.clear()
        logging.info("🧵 Lanzando hilo InfoWorker...")
        InfoWorker(url, self.signals, card).start()

    def on_info(self, item):
        item.update_data()
        item.status_lbl.setText("✅ Análisis completado. Iniciando descarga inteligente...")
        self.start_dl(item)

    def on_thumb(self, item, pix):
        item.thumb.setPixmap(pix.scaled(160, 90, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))

    def start_dl(self, item):
        if item.status == "downloading": return
        item.status = "downloading"
        w = DownloadWorker(item, self.signals)
        item.worker = w
        w.start()

    def on_prog(self, item, val, txt):
        item.progress.setValue(val)
        item.status_lbl.setText(txt)

    def on_done(self, item):
        item.progress.setValue(100)
        item.status_lbl.setText("✅ ¡Proceso completado!")
        QMessageBox.information(self, "Éxito", f"Descarga finalizada:\n{item.title_lbl.text()}")

    def remove_item(self, item):
        if item.worker: item.worker.stop()
        self.list_layout.removeWidget(item)
        self.items.remove(item)
        item.deleteLater()
