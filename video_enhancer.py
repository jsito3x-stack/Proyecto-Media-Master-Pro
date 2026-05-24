import os
import time
import threading
import subprocess
import ctypes
import re

# Reduce el ruido de logs FFmpeg en OpenCV y tolera mejor streams con frames corruptos.
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "loglevel;error|fflags;+discardcorrupt")

import cv2
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtGui import QImage, QPixmap, QIcon, QPainter, QColor, QPen
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QFrame,
    QSlider,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLineEdit,
    QProgressBar,
    QFormLayout,
    QSpinBox,
    QCheckBox,
    QSizePolicy,
)


class EnhanceSignals(QObject):
    export_progress = pyqtSignal(int, str, str)
    export_done = pyqtSignal(str)
    export_error = pyqtSignal(str)
    export_cancelled = pyqtSignal()
    scenes_ready = pyqtSignal(object)


class ClickableSlider(QWidget):
    sliderPressed = pyqtSignal()
    sliderReleased = pyqtSignal()
    sliderMoved = pyqtSignal(int)

    def __init__(self, orientation, parent=None):
        super().__init__(parent)
        self._orientation = orientation
        self._min = 0
        self._max = 0
        self._total_min = 0
        self._total_max = 0
        self._value = 0
        self._dragging = False
        self._tick_interval = 1
        self._single_step = 1
        self._page_step = 10
        self._fps = 30.0
        self._markers = []
        self._selected_marker = None
        self._thumbnails = []
        self.setMinimumHeight(172)

    def setRange(self, minimum, maximum):
        self._min = int(minimum)
        self._max = int(maximum)
        if self._max < self._min:
            self._max = self._min
        self._value = max(self._min, min(self._value, self._max))
        self.update()

    def setTimelineBounds(self, minimum, maximum):
        self._total_min = int(minimum)
        self._total_max = int(maximum)
        if self._total_max < self._total_min:
            self._total_max = self._total_min
        self.update()

    def setValue(self, value):
        self._value = max(self._min, min(int(value), self._max))
        self.update()

    def value(self):
        return self._value

    def minimum(self):
        return self._min

    def maximum(self):
        return self._max

    def setTickPosition(self, _position):
        # Compatibilidad con la API de QSlider.
        return

    def setTickInterval(self, interval):
        self._tick_interval = max(1, int(interval))
        self.update()

    def setSingleStep(self, step):
        self._single_step = max(1, int(step))

    def setPageStep(self, step):
        self._page_step = max(1, int(step))

    def setFps(self, fps):
        self._fps = max(1.0, float(fps or 30.0))
        self.update()

    def setMarkers(self, markers):
        self._markers = sorted({int(m) for m in markers if int(m) >= 0})
        self.update()

    def setThumbnails(self, thumbnails):
        self._thumbnails = list(thumbnails or [])
        self.update()

    def clearThumbnails(self):
        self._thumbnails = []
        self.update()

    def clearMarkers(self):
        self._markers = []
        self._selected_marker = None
        self.update()

    def setSelectedMarker(self, marker):
        if marker is None:
            self._selected_marker = None
        else:
            self._selected_marker = int(marker)
        self.update()

    def _value_from_x(self, x_pos):
        if self._max <= self._min:
            return self._min
        left = 8
        right = max(left + 1, self.width() - 8)
        clamped_x = max(left, min(int(x_pos), right))
        ratio = (clamped_x - left) / max(1, right - left)
        value = self._min + int(round(ratio * (self._max - self._min)))
        return max(self._min, min(value, self._max))

    def _x_from_value(self, value):
        left = 8
        right = max(left + 1, self.width() - 8)
        if self._max <= self._min:
            return left
        ratio = (int(value) - self._min) / max(1, (self._max - self._min))
        return left + int(ratio * (right - left))

    def _fmt_time(self, frame_value):
        sec = int(max(0, frame_value) / max(1.0, self._fps))
        m, s = divmod(sec, 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def mousePressEvent(self, event):
        if not self.isEnabled():
            return
        if event.button() == Qt.MouseButton.LeftButton and self._orientation == Qt.Orientation.Horizontal:
            self._dragging = True
            self.sliderPressed.emit()
            value = self._value_from_x(event.position().x())
            self.setValue(value)
            self.sliderMoved.emit(value)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self.isEnabled():
            return
        if self._dragging and self._orientation == Qt.Orientation.Horizontal:
            value = self._value_from_x(event.position().x())
            self.setValue(value)
            self.sliderMoved.emit(value)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if not self.isEnabled():
            return
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            value = self._value_from_x(event.position().x())
            self.setValue(value)
            self.sliderMoved.emit(value)
            self.sliderReleased.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        _ = event

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        bg = QColor("#101a2b") if self.isEnabled() else QColor("#1c2432")
        painter.fillRect(self.rect(), bg)

        ruler_band = 17
        strip_height = 82
        track_height = 18
        track_gap = 14

        # Centra verticalmente la timeline para evitar hueco inferior excesivo.
        content_height = ruler_band + 3 + strip_height + track_gap + track_height + 11
        top_pad = max(4, int((self.height() - content_height) / 2))

        ruler_top = top_pad
        ruler_bottom = ruler_top + ruler_band
        strip_top = ruler_bottom + 3
        track_top = strip_top + strip_height + track_gap
        left = 8
        right = max(left + 1, self.width() - 8)

        painter.setPen(QPen(QColor("#2d3f59"), 1))
        painter.drawLine(left, ruler_bottom, right, ruler_bottom)

        start = self._min
        end = self._max
        frame_span = max(1, end - start)
        visible_width = max(1, right - left)

        # Regla estilo editor: ticks menores cada 30s y mayores cada 3m.
        major_sec = 180
        minor_sec = 30
        major_frames = max(1, int(round(major_sec * self._fps)))
        minor_frames = max(1, int(round(minor_sec * self._fps)))

        # Evita saturar si el zoom muestra mucho rango.
        estimated_minor_ticks = frame_span / max(1, minor_frames)
        if estimated_minor_ticks > 220:
            factor = int(estimated_minor_ticks / 220) + 1
            minor_frames *= factor
            major_frames = max(major_frames, minor_frames * 2)

        first_tick = (start // minor_frames) * minor_frames
        if first_tick < start:
            first_tick += minor_frames

        major_px = (major_frames / float(frame_span)) * visible_width
        label_step = 1
        if major_px < 70:
            label_step = int(70 / max(1.0, major_px)) + 1

        major_index = 0
        frame = first_tick
        while frame <= end:
            x = self._x_from_value(frame)
            is_major = (frame % major_frames) == 0
            tick_h = 10 if is_major else 6
            painter.setPen(QPen(QColor("#4b637f"), 1))
            painter.drawLine(x, ruler_bottom - tick_h, x, ruler_bottom)
            if is_major:
                # Evita duplicar los labels globales de inicio/fin.
                is_global_edge = frame == self._total_min or frame == self._total_max
                if major_index % label_step == 0 and not is_global_edge:
                    painter.setPen(QPen(QColor("#8ea8c9"), 1))
                    painter.drawText(x + 3, ruler_top + 9, self._fmt_time(frame))
                major_index += 1
            frame += minor_frames

        # Mantiene visible el inicio y fin global del video en la regla.
        left_label = self._fmt_time(self._total_min)
        right_label = self._fmt_time(self._total_max)
        painter.setPen(QPen(QColor("#cde6ff"), 1))
        painter.drawText(left + 2, ruler_top + 9, left_label)
        right_w = painter.fontMetrics().horizontalAdvance(right_label)
        painter.drawText(max(left + 2, right - right_w - 2), ruler_top + 9, right_label)

        # Banda de miniaturas estilo editor de video.
        strip_width = max(1, right - left)
        painter.setPen(QPen(QColor("#1f324b"), 1))
        painter.setBrush(QColor("#0d1626"))
        painter.drawRoundedRect(left, strip_top, strip_width, strip_height, 2, 2)

        if self._thumbnails:
            count = len(self._thumbnails)
            for idx, image in enumerate(self._thumbnails):
                x = left + int((idx * strip_width) / count)
                x_next = left + int(((idx + 1) * strip_width) / count)
                w = max(1, x_next - x)
                if not image.isNull():
                    scaled = image.scaled(w, strip_height, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
                    painter.drawImage(x, strip_top, scaled)
            painter.fillRect(left, strip_top + strip_height - 13, strip_width, 13, QColor(8, 16, 28, 120))
        else:
            # Estado previo a carga: placeholder visual para mantener la altura.
            painter.fillRect(left + 1, strip_top + 1, strip_width - 2, strip_height - 2, QColor("#122038"))

        # Borde inferior en azul para mantener coherencia con los sliders.
        painter.fillRect(left, strip_top + strip_height - 5, strip_width, 5, QColor("#2f7bff"))

        painter.setPen(QPen(QColor("#1d2f47"), 1))
        painter.setBrush(QColor("#0a1424"))
        painter.drawRoundedRect(left, track_top, max(1, right - left), track_height, 5, 5)

        head_x = self._x_from_value(self._value)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#2f7bff"))
        painter.drawRoundedRect(left, track_top, max(1, head_x - left), track_height, 5, 5)

        marker_top = track_top - 4
        marker_bottom = track_top + track_height + 4
        base_pen = QPen(QColor("#74c0ff"), 1)
        painter.setPen(base_pen)

        for frame in self._markers:
            if frame < self._min or frame > self._max:
                continue
            x = self._x_from_value(frame)
            if self._selected_marker is not None and frame == self._selected_marker:
                selected_pen = QPen(QColor("#ffd166"))
                selected_pen.setWidth(2)
                painter.setPen(selected_pen)
                painter.drawLine(x, marker_top - 2, x, marker_bottom + 2)
                painter.setPen(base_pen)
            else:
                painter.drawLine(x, marker_top, x, marker_bottom)

        # Cabezal vertical en el mismo azul de desplazamiento.
        glow_pen = QPen(QColor(47, 123, 255, 120), 4)
        painter.setPen(glow_pen)
        painter.drawLine(head_x, ruler_top + 1, head_x, track_top + track_height + 6)

        head_pen = QPen(QColor("#2f7bff"), 2)
        painter.setPen(head_pen)
        painter.drawLine(head_x, ruler_top + 1, head_x, track_top + track_height + 6)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#2f7bff"))
        painter.drawRoundedRect(head_x - 5, strip_top - 4, 10, 6, 2, 2)

        painter.end()


class ExportProgressDialog(QDialog):
    def __init__(self, parent, output_path):
        super().__init__(parent)
        self.setWindowTitle("Exportando video")
        self.setMinimumWidth(540)

        layout = QVBoxLayout(self)

        self.lbl_target = QLabel(f"Destino: {output_path}")
        self.lbl_target.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.lbl_status = QLabel("Iniciando exportacion...")
        self.lbl_eta = QLabel("ETA: calculando...")

        self.btn_close = QPushButton("Cerrar")
        self.btn_close.setEnabled(False)
        self.btn_close.clicked.connect(self.accept)

        self.btn_cancel = QPushButton("Cancelar exportacion")

        layout.addWidget(self.lbl_target)
        layout.addWidget(self.progress)
        layout.addWidget(self.lbl_status)
        layout.addWidget(self.lbl_eta)
        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(self.btn_cancel)
        footer.addWidget(self.btn_close)
        layout.addLayout(footer)


class VideoExportWorker(threading.Thread):
    def __init__(self, input_path, output_path, ffmpeg_opts, duration_seconds, signals):
        super().__init__()
        self.input_path = input_path
        self.output_path = output_path
        self.ffmpeg_opts = ffmpeg_opts
        self.duration_seconds = duration_seconds
        self.signals = signals
        self._cancel_requested = False
        self._process = None

    def cancel(self):
        self._cancel_requested = True
        if self._process is not None and self._process.poll() is None:
            self._process.terminate()

    def run(self):
        try:
            output_tail = []
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                self.input_path,
                "-vf",
                self.ffmpeg_opts["vf"],
                "-threads",
                str(self.ffmpeg_opts.get("threads", 0)),
                "-c:a",
                self.ffmpeg_opts["acodec"],
                "-b:a",
                self.ffmpeg_opts["abitrate"],
            ]

            cmd.extend(self.ffmpeg_opts["video_args"])

            if self.ffmpeg_opts.get("scale"):
                cmd.extend(["-s", self.ffmpeg_opts["scale"]])

            cmd.extend(["-progress", "pipe:1", "-nostats", self.output_path])

            popen_kwargs = {
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "universal_newlines": True,
                "bufsize": 1,
            }

            priority = self.ffmpeg_opts.get("priority", "Normal")
            if os.name == "nt":
                flags = 0
                if priority == "Baja":
                    flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS
                elif priority == "Alta":
                    flags = subprocess.ABOVE_NORMAL_PRIORITY_CLASS
                if flags:
                    popen_kwargs["creationflags"] = flags

            process = subprocess.Popen(
                cmd,
                **popen_kwargs,
            )
            self._process = process

            start_time = time.time()
            last_progress = 0

            while True:
                if self._cancel_requested:
                    process.terminate()
                    self.signals.export_cancelled.emit()
                    return

                line = process.stdout.readline()
                if line == "" and process.poll() is not None:
                    break

                if line:
                    text = line.strip()
                    if text:
                        output_tail.append(text)
                        if len(output_tail) > 30:
                            output_tail = output_tail[-30:]

                if line.startswith("out_time_ms="):
                    try:
                        out_us = int(line.split("=", 1)[1].strip())
                        out_seconds = out_us / 1_000_000
                        if self.duration_seconds > 0:
                            progress = int(min(100, (out_seconds / self.duration_seconds) * 100))
                            if progress >= last_progress:
                                last_progress = progress
                                elapsed = max(0.1, time.time() - start_time)
                                if progress > 0:
                                    total_estimated = elapsed / (progress / 100)
                                    remain = max(0, int(total_estimated - elapsed))
                                    eta_text = self._format_seconds(remain)
                                else:
                                    eta_text = "calculando..."
                                self.signals.export_progress.emit(progress, f"Procesando {progress}%", f"ETA: {eta_text}")
                    except Exception:
                        continue

            process.wait()

            if self._cancel_requested:
                self.signals.export_cancelled.emit()
                return

            if process.returncode != 0:
                tail = "\n".join(output_tail[-12:]) if output_tail else "Sin detalle de FFmpeg"
                raise RuntimeError(
                    f"FFmpeg no pudo completar la exportacion (codigo {process.returncode}).\n"
                    f"Comando: {' '.join(cmd)}\n\nDetalle:\n{tail}"
                )

            self.signals.export_progress.emit(100, "Completado", "ETA: 0s")
            self.signals.export_done.emit(self.output_path)

        except Exception as exc:
            if self._cancel_requested:
                self.signals.export_cancelled.emit()
                return
            self.signals.export_error.emit(str(exc))


class SceneDetectWorker(threading.Thread):
    def __init__(self, video_path, total_frames, fps, threshold, signals):
        super().__init__()
        self.video_path = video_path
        self.total_frames = total_frames
        self.fps = fps
        self.threshold = threshold
        self.signals = signals

    def run(self):
        cap = cv2.VideoCapture(self.video_path)
        if not cap.isOpened():
            self.signals.scenes_ready.emit({"video_path": self.video_path, "scenes": []})
            return

        scene_items = []
        prev_gray = None
        step = max(1, int(self.fps))
        frame_index = 0
        threshold = float(self.threshold)

        while frame_index < self.total_frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = cap.read()
            if not ok:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if prev_gray is None:
                scene_items.append((frame_index, self._thumb_bytes(frame), self._label(frame_index)))
                prev_gray = gray
            else:
                diff = cv2.absdiff(gray, prev_gray)
                score = float(diff.mean())
                if score >= threshold:
                    scene_items.append((frame_index, self._thumb_bytes(frame), self._label(frame_index)))
                    prev_gray = gray

            if len(scene_items) >= 30:
                break

            frame_index += step

        cap.release()
        self.signals.scenes_ready.emit({"video_path": self.video_path, "scenes": scene_items})

    @staticmethod
    def _thumb_bytes(frame):
        thumb = cv2.resize(frame, (120, 68), interpolation=cv2.INTER_AREA)
        ok, data = cv2.imencode(".jpg", thumb)
        if not ok:
            return b""
        return data.tobytes()

    def _label(self, frame_index):
        sec = frame_index / max(1.0, self.fps)
        return f"{self._fmt_time(sec)}"

    @staticmethod
    def _fmt_time(seconds):
        total = int(max(0, seconds))
        m, s = divmod(total, 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    @staticmethod
    def _format_seconds(seconds):
        m, s = divmod(seconds, 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h}h {m}m {s}s"
        if m > 0:
            return f"{m}m {s}s"
        return f"{s}s"


class ExportDialog(QDialog):
    def __init__(self, parent, source_path, default_name, available_accels):
        super().__init__(parent)
        self.setWindowTitle("Opciones de guardado")
        self.setMinimumWidth(620)
        self.source_path = source_path

        layout = QVBoxLayout(self)

        form = QFormLayout()

        self.combo_resolution = QComboBox()
        self.combo_resolution.addItems([
            "Original",
            "1280x720",
            "1920x1080",
            "2560x1440",
            "3840x2160",
        ])

        self.combo_vcodec = QComboBox()
        self.combo_vcodec.addItems(["H264 (libx264)", "H265 (libx265)", "VP9 (libvpx-vp9)"])

        self.combo_acodec = QComboBox()
        self.combo_acodec.addItems(["AAC (aac)", "Opus (libopus)", "MP3 (libmp3lame)"])

        self.combo_container = QComboBox()
        self.combo_container.addItems(["mp4", "mkv", "webm"])
        self.combo_container.currentTextChanged.connect(self._sync_extension)

        self.combo_preset = QComboBox()
        self.combo_preset.addItems(["ultrafast", "fast", "medium", "slow"])
        self.combo_preset.setCurrentText("fast")

        self.combo_accel = QComboBox()
        self.combo_accel.addItems(available_accels)

        self.combo_priority = QComboBox()
        self.combo_priority.addItems(["Baja", "Normal", "Alta"])
        self.combo_priority.setCurrentText("Normal")

        self.spin_crf = QSpinBox()
        self.spin_crf.setRange(16, 36)
        self.spin_crf.setValue(22)

        self.line_path = QLineEdit()
        suggested = os.path.join(os.path.dirname(source_path), f"{default_name}.mp4")
        self.line_path.setText(suggested)

        btn_browse = QPushButton("Elegir ruta...")
        btn_browse.clicked.connect(self._browse_output)

        path_row = QHBoxLayout()
        path_row.addWidget(self.line_path)
        path_row.addWidget(btn_browse)

        path_wrapper = QWidget()
        path_wrapper.setLayout(path_row)

        form.addRow("Resolucion:", self.combo_resolution)
        form.addRow("Codec de video:", self.combo_vcodec)
        form.addRow("Codec de audio:", self.combo_acodec)
        form.addRow("Contenedor:", self.combo_container)
        form.addRow("Preset:", self.combo_preset)
        form.addRow("Aceleracion:", self.combo_accel)
        form.addRow("Prioridad proceso:", self.combo_priority)
        form.addRow("Calidad (CRF):", self.spin_crf)
        form.addRow("Guardar en:", path_wrapper)

        layout.addLayout(form)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        self.progress.setVisible(False)

        self.lbl_status = QLabel("")
        self.lbl_eta = QLabel("")

        layout.addWidget(self.progress)
        layout.addWidget(self.lbl_status)
        layout.addWidget(self.lbl_eta)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = self.buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = self.buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if save_btn is not None:
            save_btn.setText("Guardar")
        if cancel_btn is not None:
            cancel_btn.setText("Cancelar")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def _sync_extension(self):
        target_ext = self.combo_container.currentText()
        current = self.line_path.text().strip()
        if not current:
            return
        base, _ = os.path.splitext(current)
        self.line_path.setText(f"{base}.{target_ext}")

    def _browse_output(self):
        container = self.combo_container.currentText()
        current = self.line_path.text().strip()
        initial_dir = os.path.dirname(current) if current else os.path.dirname(self.source_path)
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar video mejorado",
            current,
            f"Video (*.{container});;Todos (*.*)",
        )
        if selected:
            base, ext = os.path.splitext(selected)
            if not ext:
                selected = f"{base}.{container}"
            self.line_path.setText(selected)

    def export_options(self):
        vcodec_map = {
            "H264 (libx264)": "libx264",
            "H265 (libx265)": "libx265",
            "VP9 (libvpx-vp9)": "libvpx-vp9",
        }
        acodec_map = {
            "AAC (aac)": "aac",
            "Opus (libopus)": "libopus",
            "MP3 (libmp3lame)": "libmp3lame",
        }
        return {
            "resolution": self.combo_resolution.currentText(),
            "vcodec": vcodec_map[self.combo_vcodec.currentText()],
            "acodec": acodec_map[self.combo_acodec.currentText()],
            "container": self.combo_container.currentText(),
            "preset": self.combo_preset.currentText(),
            "accel": self.combo_accel.currentText(),
            "priority": self.combo_priority.currentText(),
            "crf": self.spin_crf.value(),
            "output_path": self.line_path.text().strip(),
        }


class VideoEnhancerWidget(QWidget):
    RESOLUTION_AUTO_TOKEN = "__AUTO_RESOLUTION__"
    RESOLUTION_TIERS = [
        (240, "240p"),
        (360, "360p"),
        (480, "480p"),
        (720, "720p"),
        (1080, "1080p"),
        (1440, "2K"),
        (2160, "4K"),
        (4320, "8K"),
    ]

    def __init__(self):
        super().__init__()
        self.video_path = ""
        self.cap = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._next_frame)
        self.fps = 30.0
        self.duration = 0.0
        self.total_frames = 0
        self.source_width = 0
        self.source_height = 0
        self.current_frame_raw = None
        self.current_frame_processed = None
        self.preview_frame_counter = 0
        self.read_fail_count = 0
        self.is_playing = False
        self.was_playing_before_seek = False
        self.timeline_zoom_factor = 1.0
        self.applying_profile = False
        self.scene_worker = None
        self.available_accels = ["CPU"]
        self.hardware_profile = {
            "cpu_cores": max(1, os.cpu_count() or 1),
            "ram_gb": 8.0,
            "ram_available_gb": 4.0,
            "ram_reserved_gb": 2.0,
            "ram_usable_gb": 2.0,
            "tier": "medio",
            "cpu_reserved": 1,
            "worker_cores": max(1, (os.cpu_count() or 4) - 1),
            "ffmpeg_threads": max(1, (os.cpu_count() or 4) - 1),
            "preview_frame_stride": 1,
            "preview_denoise_factor": 1.0,
            "preview_max_upscale": 2.0,
        }
        self.current_export_output_path = ""
        self.updating_scene_preset = False
        self.scene_markers = []

        self.signals = EnhanceSignals()
        self.signals.export_progress.connect(self._on_export_progress)
        self.signals.export_done.connect(self._on_export_done)
        self.signals.export_error.connect(self._on_export_error)
        self.signals.export_cancelled.connect(self._on_export_cancelled)

        self.export_dialog = None
        self.progress_dialog = None
        self.export_worker = None

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout()
        root.setContentsMargins(20, 20, 20, 20)

        panel = QFrame()
        panel.setObjectName("MainPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(20, 20, 20, 20)
        panel_layout.setSpacing(14)

        title = QLabel("Mejora de Video")
        title.setObjectName("TitleApp")
        desc = QLabel("Realiza mejoras con los filtros automaticos o personalizados y previsualiza original vs procesado en tiempo real.")
        desc.setObjectName("DescApp")

        self.lbl_accel = QLabel("Aceleracion detectada: CPU")
        self.lbl_accel.setObjectName("MetaLabel")

        self.lbl_hardware = QLabel("Hardware: detectando...")
        self.lbl_hardware.setObjectName("MetaLabel")

        perf_row = QHBoxLayout()
        perf_row.addWidget(QLabel("Perfil global:"))
        self.combo_performance = QComboBox()
        self.combo_performance.addItems(["Automatico", "Max rendimiento", "Max calidad"])
        self.combo_performance.currentTextChanged.connect(self._on_performance_profile_changed)
        self.combo_performance.setMinimumWidth(130)
        perf_row.addWidget(self.combo_performance)
        perf_row.addStretch()

        load_row = QHBoxLayout()
        load_row.setSpacing(8)
        self.lbl_video = QLabel("Ningun video cargado")
        self.lbl_video.setObjectName("MetaLabel")
        self.lbl_video.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.lbl_video.setMinimumWidth(220)
        btn_load = QPushButton("Cargar video")
        btn_load.setObjectName("MainBtn")
        btn_load.setFixedWidth(130)
        btn_load.clicked.connect(self._load_video)
        load_row.addWidget(btn_load)
        load_row.addWidget(self.lbl_video, 1)
        load_row.addStretch()

        transport_row = QHBoxLayout()
        transport_row.setSpacing(10)
        transport_row.setContentsMargins(0, 8, 0, 0)
        self.btn_play = QPushButton("Reproducir")
        self.btn_play.setObjectName("MainBtn")
        self.btn_play.setFixedWidth(110)
        self.btn_play.setEnabled(False)
        self.btn_play.clicked.connect(self._toggle_play)

        self.sld_timeline = ClickableSlider(Qt.Orientation.Horizontal)
        self.sld_timeline.setRange(0, 0)
        self.sld_timeline.setEnabled(False)
        self.sld_timeline.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.sld_timeline.setTickInterval(1)
        self.sld_timeline.sliderPressed.connect(self._on_timeline_pressed)
        self.sld_timeline.sliderReleased.connect(self._on_timeline_released)
        self.sld_timeline.sliderMoved.connect(self._on_timeline_moved)

        self.lbl_time = QLabel("00:00 / 00:00")
        self.lbl_time.setObjectName("MetaLabel")
        self.lbl_time.setFixedWidth(130)
        self.lbl_time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.lbl_zoom = QLabel("Zoom x1.0")
        self.lbl_zoom.setObjectName("MetaLabel")
        self.lbl_zoom.setMinimumWidth(92)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.sld_timeline_zoom = QSlider(Qt.Orientation.Horizontal)
        self.sld_timeline_zoom.setRange(10, 80)
        self.sld_timeline_zoom.setValue(10)
        self.sld_timeline_zoom.setFixedWidth(150)
        self.sld_timeline_zoom.setEnabled(False)
        self.sld_timeline_zoom.valueChanged.connect(self._on_timeline_zoom_changed)

        btn_save = QPushButton("Guardar video mejorado")
        btn_save.setObjectName("AddBtn")
        btn_save.setFixedHeight(34)
        btn_save.setFixedWidth(100)
        btn_save.clicked.connect(self._open_export_dialog)
        btn_save.setText("Guardar")

        transport_row.addWidget(self.btn_play)
        transport_row.addStretch()
        transport_row.addWidget(btn_save)

        controls = QFrame()
        controls.setObjectName("FiltersPanel")
        controls.setStyleSheet("QFrame { background-color: #102035; border-radius: 10px; }")
        controls_layout = QVBoxLayout(controls)
        controls_layout.setContentsMargins(16, 12, 16, 12)
        controls_layout.setSpacing(10)

        header_block = QVBoxLayout()
        header_block.setContentsMargins(0, 0, 0, 0)
        header_block.setSpacing(4)

        lbl_filters = QLabel("Filtros")
        lbl_filters.setObjectName("FiltersTitle")
        header_block.addWidget(lbl_filters)

        self.combo_profile = QComboBox()
        self.combo_profile.addItems(["Automatico", "Personalizado", "Suave", "Cine", "Nitido", "Restauracion"])
        self.combo_profile.setFixedWidth(160)
        self.combo_profile.setCurrentText("Personalizado")
        self.combo_profile.currentTextChanged.connect(self._apply_profile)

        profile_row = QHBoxLayout()
        profile_row.setSpacing(8)
        lbl_profile = QLabel("Perfil rapido")
        lbl_profile.setMinimumWidth(170)
        profile_row.addWidget(lbl_profile)
        profile_row.addWidget(self.combo_profile)
        profile_row.addStretch()
        header_block.addLayout(profile_row)

        controls_layout.addLayout(header_block)

        self.adjustments = {}
        self.adjustments["resolution"] = self._create_resolution_adjustment(controls_layout)
        self.adjustments["denoise"] = self._create_adjustment(controls_layout, "Reduccion de ruido", 0, 40, 10, 14, False)
        self.adjustments["white_balance"] = self._create_adjustment(controls_layout, "Balance de blancos", -80, 80, 0, 6, False)
        self.adjustments["brightness"] = self._create_adjustment(controls_layout, "Brillo", -80, 80, 0, 8, False)
        self.adjustments["contrast"] = self._create_adjustment(controls_layout, "Contraste", -80, 80, 10, 12, False)
        self.adjustments["tone"] = self._create_adjustment(controls_layout, "Tonalidad", -80, 80, 0, 6, False)
        self.adjustments["color"] = self._create_adjustment(controls_layout, "Correccion de color", -80, 80, 10, 10, False)
        self.adjustments["sharpen"] = self._create_adjustment(controls_layout, "Enfoque", 0, 100, 20, 28, False)

        self.lbl_adjustment_state = QLabel("Correcciones activas: 0/8")
        self.lbl_adjustment_state.setObjectName("MetaLabel")
        controls_layout.addWidget(self.lbl_adjustment_state)

        self._connect_manual_control_events()
        self._set_all_adjustments_inactive()
        self._detect_system_resources()
        self._detect_available_acceleration()
        self._update_adjustment_state_label()

        controls.setMinimumWidth(470)
        controls.setMinimumHeight(320)

        top_row = QHBoxLayout()
        top_row.setSpacing(18)

        info_col = QVBoxLayout()
        info_col.setSpacing(10)
        info_col.addWidget(title)
        info_col.addWidget(desc)
        info_col.addWidget(self.lbl_accel)
        info_col.addWidget(self.lbl_hardware)
        info_col.addLayout(perf_row)
        info_col.addStretch()

        top_row.addLayout(info_col, 3)
        top_row.addWidget(controls, 2)
        panel_layout.addLayout(top_row)

        panel_layout.addLayout(load_row)

        preview_row = QHBoxLayout()
        preview_row.setSpacing(12)

        self.lbl_preview_original = QLabel("Vista original")
        self.lbl_preview_original.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview_original.setMinimumSize(420, 240)
        self.lbl_preview_original.setStyleSheet("background-color: #0d1829; border-radius: 8px; border: 1px solid #2a3f5f;")

        self.lbl_preview_processed = QLabel("Vista mejorada")
        self.lbl_preview_processed.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview_processed.setMinimumSize(420, 240)
        self.lbl_preview_processed.setStyleSheet("background-color: #0d1829; border-radius: 8px; border: 1px solid #2a3f5f;")

        preview_row.addWidget(self.lbl_preview_original, 1)
        preview_row.addWidget(self.lbl_preview_processed, 1)
        panel_layout.addLayout(preview_row)

        timeline_panel = QFrame()
        timeline_panel.setObjectName("TimelinePanel")
        timeline_panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        timeline_layout = QVBoxLayout(timeline_panel)
        timeline_layout.setContentsMargins(10, 8, 10, 8)
        timeline_layout.setSpacing(5)

        timeline_header_row = QHBoxLayout()
        timeline_header_row.setSpacing(8)
        timeline_header = QLabel("Linea de tiempo")
        timeline_header.setObjectName("MetaLabel")
        timeline_header.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        timeline_header_row.addWidget(timeline_header)
        timeline_header_row.addStretch()
        timeline_header_row.addWidget(self.lbl_zoom)
        timeline_header_row.addWidget(self.sld_timeline_zoom)
        timeline_layout.addLayout(timeline_header_row)
        timeline_layout.addWidget(self.sld_timeline)
        panel_layout.addWidget(timeline_panel)
        panel_layout.addSpacing(12)
        panel_layout.addLayout(transport_row)

        root.addWidget(panel)
        self.setLayout(root)

    @staticmethod
    def _make_slider(min_val, max_val, initial):
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(initial)
        return slider

    @staticmethod
    def _control_row(label_text, slider):
        row = QHBoxLayout()
        lbl = QLabel(label_text)
        lbl.setFixedWidth(130)
        row.addWidget(lbl)
        row.addWidget(slider, 1)
        return row

    @staticmethod
    def _combo_row(label_text, combo):
        row = QHBoxLayout()
        lbl = QLabel(label_text)
        lbl.setFixedWidth(130)
        row.addWidget(lbl)
        row.addWidget(combo)
        row.addStretch()
        return row

    def _create_adjustment(self, parent_layout, label_text, min_val, max_val, default_val, auto_val, enabled_default):
        row = QHBoxLayout()
        row.setSpacing(8)

        lbl_name = QLabel(label_text)
        lbl_name.setMinimumWidth(170)
        chk_enable = QCheckBox("Personalizado")
        chk_enable.setChecked(enabled_default)
        chk_auto = QCheckBox("Auto")
        chk_auto.setChecked(False)
        slider = self._make_slider(min_val, max_val, default_val)

        row.addWidget(lbl_name)
        row.addWidget(chk_auto)
        row.addWidget(chk_enable)
        row.addWidget(slider, 1)
        parent_layout.addLayout(row)

        data = {
            "key": label_text,
            "kind": "slider",
            "enabled": chk_enable,
            "auto": chk_auto,
            "slider": slider,
            "auto_value": auto_val,
            "recommended_value": default_val,
        }

        chk_enable.toggled.connect(self._on_adjustment_ui_changed)
        chk_auto.toggled.connect(self._on_adjustment_ui_changed)
        slider.valueChanged.connect(self._on_adjustment_ui_changed)
        self._update_single_adjustment_state(data)
        return data

    def _create_resolution_adjustment(self, parent_layout):
        row = QHBoxLayout()
        row.setSpacing(8)

        lbl_name = QLabel("Mejora de resolucion")
        lbl_name.setMinimumWidth(170)
        chk_enable = QCheckBox("Personalizado")
        chk_enable.setChecked(False)
        chk_auto = QCheckBox("Auto")
        chk_auto.setChecked(False)
        combo = QComboBox()
        combo.addItems([label for _, label in self.RESOLUTION_TIERS])
        combo.setEditable(True)
        combo.setCurrentText("720p")
        combo.setMinimumWidth(95)

        row.addWidget(lbl_name)
        row.addWidget(chk_auto)
        row.addWidget(chk_enable)
        row.addWidget(combo, 1)
        parent_layout.addLayout(row)

        data = {
            "key": "resolution",
            "kind": "combo",
            "enabled": chk_enable,
            "auto": chk_auto,
            "combo": combo,
            "auto_value": self.RESOLUTION_AUTO_TOKEN,
            "recommended_value": "720p",
        }

        chk_enable.toggled.connect(self._on_adjustment_ui_changed)
        chk_auto.toggled.connect(self._on_adjustment_ui_changed)
        combo.currentTextChanged.connect(self._on_adjustment_ui_changed)
        self._update_single_adjustment_state(data)
        return data

    def _update_single_adjustment_state(self, adj):
        is_enabled = adj["enabled"].isChecked()
        is_auto = adj["auto"].isChecked()

        if adj["kind"] == "slider":
            adj["slider"].setEnabled(is_enabled and not is_auto)
        else:
            adj["combo"].setEnabled(is_enabled and not is_auto)

    def _set_all_adjustments_inactive(self):
        for adj in self.adjustments.values():
            adj["auto"].blockSignals(True)
            adj["enabled"].blockSignals(True)
            adj["auto"].setChecked(False)
            adj["enabled"].setChecked(False)
            adj["auto"].blockSignals(False)
            adj["enabled"].blockSignals(False)
            self._update_single_adjustment_state(adj)

    def _enforce_exclusive_mode(self, adj, changed):
        if changed is adj["auto"] and adj["auto"].isChecked() and adj["enabled"].isChecked():
            adj["enabled"].blockSignals(True)
            adj["enabled"].setChecked(False)
            adj["enabled"].blockSignals(False)
            return

        if changed is adj["enabled"] and adj["enabled"].isChecked() and adj["auto"].isChecked():
            adj["auto"].blockSignals(True)
            adj["auto"].setChecked(False)
            adj["auto"].blockSignals(False)
            return

    def _on_adjustment_ui_changed(self, *_):
        changed = self.sender()
        for adj in self.adjustments.values():
            self._enforce_exclusive_mode(adj, changed)
            self._update_single_adjustment_state(adj)

            if changed is adj["enabled"] and adj["enabled"].isChecked():
                self._ensure_visible_effect_for_enabled_adjustment(adj)

        self._update_adjustment_state_label()

        self._mark_profile_custom()
        self._rerender_current_frame()

    def _ensure_visible_effect_for_enabled_adjustment(self, adj):
        if adj["kind"] == "slider":
            if adj["auto"].isChecked():
                return
            current = adj["slider"].value()
            if current == 0:
                adj["slider"].setValue(adj["recommended_value"])
            return

        if adj["auto"].isChecked():
            return
        current = adj["combo"].currentText()
        if not current.strip():
            adj["combo"].setCurrentText(adj["recommended_value"])

    @staticmethod
    def _resolution_label_from_height(height):
        h = int(max(1, height))
        if h == 1440:
            return "2K"
        if h == 2160:
            return "4K"
        if h == 4320:
            return "8K"
        return f"{h}p"

    def _populate_resolution_options(self, source_height):
        adj = self.adjustments.get("resolution")
        if not adj:
            return

        combo = adj["combo"]
        current_text = combo.currentText().strip()
        tiers = [tier for tier in self.RESOLUTION_TIERS if tier[0] > int(max(0, source_height))]
        if not tiers:
            tiers = [self.RESOLUTION_TIERS[-1]]

        display_labels = [self._format_resolution_choice(height, label) for height, label in tiers]

        combo.blockSignals(True)
        combo.clear()
        combo.addItems(display_labels)
        combo.blockSignals(False)

        recommended = tiers[0][1]
        adj["recommended_value"] = recommended

        if current_text and any(label == current_text for _, label in tiers):
            combo.setCurrentText(current_text)
        else:
            combo.setCurrentText(recommended)

    @classmethod
    def _parse_resolution_target_height(cls, text):
        if not text:
            return None

        raw = str(text).strip().lower()
        match = re.search(r"(\d+\s*p|[248]\s*k)", raw)
        if match:
            raw = match.group(1).replace(" ", "")
        elif "(" in raw:
            raw = raw.split("(", 1)[0].strip()

        aliases = {
            "2k": 1440,
            "4k": 2160,
            "8k": 4320,
        }
        if raw in aliases:
            return aliases[raw]

        if raw.endswith("p"):
            raw = raw[:-1]

        digits = "".join(ch for ch in raw if ch.isdigit())
        if not digits:
            return None

        try:
            value = int(digits)
        except Exception:
            return None

        if value <= 0:
            return None
        if value in (1440, 2160, 4320):
            return value
        return value

    def _format_resolution_choice(self, height, label):
        source_w = int(self.source_width) if self.source_width > 0 else 0
        source_h = int(self.source_height) if self.source_height > 0 else 0
        target_h = int(max(1, height))

        if source_w > 0 and source_h > 0:
            ratio = source_w / float(max(1, source_h))
        else:
            ratio = 16.0 / 9.0

        target_w = int(round(target_h * ratio))
        if target_w % 2 != 0:
            target_w += 1

        return f"{label} ({target_w}x{target_h})"

    def _update_adjustment_state_label(self):
        total = len(self.adjustments)
        active = 0
        auto_count = 0
        custom_count = 0

        for adj in self.adjustments.values():
            is_auto = adj["auto"].isChecked()
            is_custom = adj["enabled"].isChecked()
            if not is_auto and not is_custom:
                continue
            active += 1
            if is_auto:
                auto_count += 1
            if is_custom:
                custom_count += 1

        self.lbl_adjustment_state.setText(
            f"Correcciones activas: {active}/{total} (Auto: {auto_count} | Personalizado: {custom_count})"
        )

    def _get_adjustment_value(self, key):
        adj = self.adjustments[key]
        if adj["auto"].isChecked():
            return adj["auto_value"]

        if not adj["enabled"].isChecked():
            return None

        if adj["kind"] == "slider":
            return adj["slider"].value()
        return adj["combo"].currentText()

    def _get_resolution_factor(self, frame_width, frame_height):
        value = self._get_adjustment_value("resolution")
        if value is None:
            # Filtro de resolucion desactivado.
            return 1.0

        if value == self.RESOLUTION_AUTO_TOKEN:
            # Auto: pasa al siguiente nivel de resolucion disponible.
            current_h = int(max(1, frame_height))
            for target_h, _ in self.RESOLUTION_TIERS:
                if target_h > current_h:
                    return max(1.0, target_h / float(current_h))
            return 1.0

        target_h = self._parse_resolution_target_height(value)
        if target_h is not None:
            return max(1.0, target_h / float(max(1, frame_height)))

        return 1.0

    def _detect_system_resources(self):
        cpu_cores = max(1, os.cpu_count() or 1)
        ram_gb, ram_available_gb = self._detect_ram_stats_gb()

        # Reserva estable para mantener el sistema fluido durante preview/export.
        ram_reserved_gb = max(2.0, ram_gb * 0.2)
        ram_usable_gb = max(1.5, min(max(1.5, ram_gb - ram_reserved_gb), max(1.5, ram_available_gb - 1.0)))

        cpu_reserved = 2 if cpu_cores >= 8 else 1
        worker_cores = max(1, cpu_cores - cpu_reserved)

        if worker_cores >= 10 and ram_usable_gb >= 20:
            tier = "alto"
            preview_stride = 1
            denoise_factor = 1.0
            max_upscale = 2.0
        elif worker_cores >= 6 and ram_usable_gb >= 12:
            tier = "medio"
            preview_stride = 1
            denoise_factor = 0.85
            max_upscale = 1.75
        else:
            tier = "basico"
            preview_stride = 2
            denoise_factor = 0.65
            max_upscale = 1.5

        perf_mode = self.combo_performance.currentText() if hasattr(self, "combo_performance") else "Automatico"
        if perf_mode == "Max rendimiento":
            preview_stride = max(1, preview_stride + 1)
            denoise_factor = max(0.5, denoise_factor * 0.85)
            max_upscale = min(max_upscale, 1.5)
            ffmpeg_threads = max(1, worker_cores)
        elif perf_mode == "Max calidad":
            preview_stride = 1
            denoise_factor = min(1.0, denoise_factor * 1.05)
            max_upscale = min(2.0, max_upscale + 0.25)
            ffmpeg_threads = max(1, worker_cores - 1)
        else:
            ffmpeg_threads = max(1, worker_cores - 1)

        cv_threads = max(1, worker_cores - 1)
        self.hardware_profile = {
            "cpu_cores": cpu_cores,
            "ram_gb": ram_gb,
            "ram_available_gb": ram_available_gb,
            "ram_reserved_gb": ram_reserved_gb,
            "ram_usable_gb": ram_usable_gb,
            "tier": tier,
            "cpu_reserved": cpu_reserved,
            "worker_cores": worker_cores,
            "ffmpeg_threads": ffmpeg_threads,
            "cv_threads": cv_threads,
            "preview_frame_stride": preview_stride,
            "preview_denoise_factor": denoise_factor,
            "preview_max_upscale": max_upscale,
            "perf_mode": perf_mode,
        }

        cv2.setNumThreads(cv_threads)
        try:
            cv2.ocl.setUseOpenCL(True)
        except Exception:
            pass

        self.lbl_hardware.setText(
            f"Hardware: CPU {cpu_cores} (reserva {cpu_reserved}) | RAM {ram_gb:.1f} GB (reserva {ram_reserved_gb:.1f}) | "
            f"Perfil {tier}/{perf_mode} | Hilos FFmpeg {ffmpeg_threads}"
        )

    @staticmethod
    def _detect_ram_stats_gb():
        try:
            if os.name == "nt":
                class MEMORYSTATUSEX(ctypes.Structure):
                    _fields_ = [
                        ("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                    ]

                stat = MEMORYSTATUSEX()
                stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
                if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                    total = stat.ullTotalPhys / (1024 ** 3)
                    available = stat.ullAvailPhys / (1024 ** 3)
                    return total, available

            page_size = os.sysconf("SC_PAGE_SIZE")
            pages = os.sysconf("SC_PHYS_PAGES")
            total = (page_size * pages) / (1024 ** 3)
            return total, max(1.0, total * 0.4)
        except Exception:
            return 8.0, 4.0

    def _on_performance_profile_changed(self, _profile):
        self._detect_system_resources()
        self._rerender_current_frame()

    def _rerender_current_frame(self):
        if self.current_frame_raw is not None:
            processed = self._apply_filters(self.current_frame_raw.copy(), preview_mode=True)
            self.current_frame_processed = processed
            self._set_preview(self.lbl_preview_original, self.current_frame_raw)
            self._set_preview(self.lbl_preview_processed, processed)
            return

        if self.cap is not None:
            self._seek_and_render(self.sld_timeline.value())

    def _load_video(self):
        # Reevalua recursos del equipo en cada carga para ajustar preview/export.
        self._detect_system_resources()

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir video",
            "",
            "Videos (*.mp4 *.mkv *.webm *.mov *.avi)",
        )
        if not path:
            return

        self.video_path = path
        self.lbl_video.setText(os.path.basename(path))

        if self.cap is not None:
            self.cap.release()
            self.current_frame_raw = None

        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            QMessageBox.critical(self, "Error", "No se pudo abrir el video seleccionado.")
            return

        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.sld_timeline.setFps(self.fps)
        frame_count = self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        self.duration = (frame_count / self.fps) if self.fps > 0 else 0.0
        self.total_frames = int(frame_count)
        self.source_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self.source_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        self.preview_frame_counter = 0
        self.current_frame_processed = None

        self._populate_resolution_options(self.source_height)

        self.sld_timeline.setRange(0, max(0, self.total_frames - 1))
        self.sld_timeline.setTimelineBounds(0, max(0, self.total_frames - 1))
        self.sld_timeline.setValue(0)
        self.sld_timeline.setThumbnails(self._generate_timeline_thumbnails(path, self.total_frames))
        self.sld_timeline.clearMarkers()
        self.scene_markers = []
        self.sld_timeline.setEnabled(self.total_frames > 0)
        self.sld_timeline_zoom.setEnabled(self.total_frames > 0)
        self.sld_timeline_zoom.setValue(10)
        self.timeline_zoom_factor = 1.0
        self.lbl_zoom.setText("Zoom x1.0")
        self._refresh_timeline_window(0)
        self.btn_play.setEnabled(True)
        self.is_playing = False
        self.btn_play.setText("Reproducir")
        self._seek_and_render(0)

        self.timer.stop()

    def _generate_timeline_thumbnails(self, video_path, total_frames, count=20):
        if not video_path or total_frames <= 0:
            return []

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return []

        thumbs = []
        try:
            sample_count = max(6, int(count))
            max_idx = max(0, total_frames - 1)
            for i in range(sample_count):
                ratio = i / max(1, sample_count - 1)
                frame_idx = int(round(max_idx * ratio))
                cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
                ok, frame = cap.read()
                if not ok:
                    continue
                thumb = cv2.resize(frame, (192, 82), interpolation=cv2.INTER_AREA)
                rgb = cv2.cvtColor(thumb, cv2.COLOR_BGR2RGB)
                h, w, ch = rgb.shape
                img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
                thumbs.append(img)
        finally:
            cap.release()

        return thumbs

    def _next_frame(self):
        if self.cap is None:
            return

        ok, frame = self._safe_read_frame()
        if not ok:
            self.read_fail_count += 1
            # Tolera algunos frames corruptos antes de reiniciar el stream.
            if self.read_fail_count <= 3:
                return
            self.read_fail_count = 0
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self._update_timeline_ui(0)
            return

        self.read_fail_count = 0

        self.current_frame_raw = frame.copy()
        self.preview_frame_counter += 1
        stride = max(1, int(self.hardware_profile.get("preview_frame_stride", 1)))
        if stride > 1 and (self.preview_frame_counter % stride != 0) and self.current_frame_processed is not None:
            processed = self.current_frame_processed
        else:
            processed = self._apply_filters(self.current_frame_raw.copy(), preview_mode=True)
            self.current_frame_processed = processed
        self._set_preview(self.lbl_preview_original, self.current_frame_raw)
        self._set_preview(self.lbl_preview_processed, processed)
        current = max(0, int(self.cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1)
        self._update_timeline_ui(current)

    def _set_preview(self, label, frame_bgr):
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        image = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        pix = QPixmap.fromImage(image)
        scaled = pix.scaled(label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        label.setPixmap(scaled)

    def _apply_filters(self, frame, preview_mode=False):
        factor = self._get_resolution_factor(frame.shape[1], frame.shape[0])
        if preview_mode:
            factor = min(factor, float(self.hardware_profile.get("preview_max_upscale", 2.0)))
        if factor > 1.0:
            frame = cv2.resize(frame, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)

        denoise_value = self._get_adjustment_value("denoise")
        if denoise_value is not None:
            strength = max(1, int(denoise_value))
            if preview_mode:
                strength = max(1, int(strength * float(self.hardware_profile.get("preview_denoise_factor", 1.0))))
                frame = cv2.fastNlMeansDenoisingColored(frame, None, strength, strength, 5, 11)
            else:
                frame = cv2.fastNlMeansDenoisingColored(frame, None, strength, strength, 7, 21)

        white_balance_value = self._get_adjustment_value("white_balance")
        if white_balance_value is not None:
            wb = int(white_balance_value) / 100.0
            if abs(wb) > 0.001:
                b, g, r = cv2.split(frame)
                if wb > 0:
                    r = cv2.convertScaleAbs(r, alpha=1.0 + (wb * 0.35), beta=0)
                    b = cv2.convertScaleAbs(b, alpha=max(0.2, 1.0 - (wb * 0.25)), beta=0)
                else:
                    cool = abs(wb)
                    b = cv2.convertScaleAbs(b, alpha=1.0 + (cool * 0.35), beta=0)
                    r = cv2.convertScaleAbs(r, alpha=max(0.2, 1.0 - (cool * 0.25)), beta=0)
                frame = cv2.merge((b, g, r))

        brightness_value = self._get_adjustment_value("brightness")
        if brightness_value is not None:
            beta = int((int(brightness_value) / 100.0) * 80.0)
            if beta != 0:
                frame = cv2.convertScaleAbs(frame, alpha=1.0, beta=beta)

        contrast_value = self._get_adjustment_value("contrast")
        if contrast_value is not None:
            contrast = 1.0 + (int(contrast_value) / 100.0)
            frame = cv2.convertScaleAbs(frame, alpha=max(0.2, contrast), beta=0)

        tone_value = self._get_adjustment_value("tone")
        tone = (int(tone_value) / 100.0) if tone_value is not None else 0.0
        if abs(tone) > 0.001:
            b, g, r = cv2.split(frame)
            r = cv2.addWeighted(r, 1.0 + max(0, tone) * 0.6, r, 0, 0)
            b = cv2.addWeighted(b, 1.0 + max(0, -tone) * 0.6, b, 0, 0)
            frame = cv2.merge((b, g, r))

        color_value = self._get_adjustment_value("color")
        sat_delta = (int(color_value) / 100.0) if color_value is not None else 0.0
        if abs(sat_delta) > 0.001:
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV).astype("float32")
            hsv[:, :, 1] *= (1.0 + sat_delta)
            hsv[:, :, 1] = hsv[:, :, 1].clip(0, 255)
            frame = cv2.cvtColor(hsv.astype("uint8"), cv2.COLOR_HSV2BGR)

        sharpen_value = self._get_adjustment_value("sharpen")
        sharpen = (int(sharpen_value) / 100.0) if sharpen_value is not None else 0.0
        if sharpen > 0:
            blur = cv2.GaussianBlur(frame, (0, 0), 2.0)
            frame = cv2.addWeighted(frame, 1.0 + sharpen, blur, -sharpen, 0)

        return frame

    def _open_export_dialog(self):
        if not self.video_path:
            QMessageBox.warning(self, "Video", "Carga primero un video para guardar.")
            return

        base_name = os.path.splitext(os.path.basename(self.video_path))[0] + "_mejorado"
        self.export_dialog = ExportDialog(self, self.video_path, base_name, self.available_accels)

        if self.export_dialog.exec() != QDialog.DialogCode.Accepted:
            return

        opts = self.export_dialog.export_options()
        opts = self._normalize_export_options(opts)

        perf_mode = self.hardware_profile.get("perf_mode", "Automatico")
        if perf_mode == "Max rendimiento":
            opts["preset"] = "ultrafast"
            if opts.get("priority") == "Normal":
                opts["priority"] = "Alta"
        elif perf_mode == "Max calidad":
            opts["preset"] = "slow"
            if opts.get("priority") == "Normal":
                opts["priority"] = "Baja"

        output_path = opts["output_path"]
        if not output_path:
            QMessageBox.warning(self, "Ruta", "Selecciona una ruta de salida valida.")
            return

        output_dir = os.path.dirname(output_path)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)

        ffmpeg_opts = self._build_ffmpeg_options(opts)
        self.current_export_output_path = output_path

        self.progress_dialog = ExportProgressDialog(self, output_path)
        self.progress_dialog.btn_cancel.clicked.connect(self._cancel_export)

        self.export_worker = VideoExportWorker(
            self.video_path,
            output_path,
            ffmpeg_opts,
            self.duration,
            self.signals,
        )
        self.export_worker.start()
        self.progress_dialog.exec()

    def _normalize_export_options(self, opts):
        fixed = dict(opts)
        container = fixed.get("container", "mp4")
        vcodec = fixed.get("vcodec", "libx264")
        acodec = fixed.get("acodec", "aac")
        notes = []

        if container == "webm":
            if vcodec != "libvpx-vp9":
                fixed["vcodec"] = "libvpx-vp9"
                notes.append("Video ajustado a VP9 para WebM")
            if acodec != "libopus":
                fixed["acodec"] = "libopus"
                notes.append("Audio ajustado a Opus para WebM")

        elif container == "mp4":
            if vcodec == "libvpx-vp9":
                fixed["vcodec"] = "libx264"
                notes.append("Video ajustado a H.264 para MP4")
            if acodec == "libopus":
                fixed["acodec"] = "aac"
                notes.append("Audio ajustado a AAC para MP4")

        if notes:
            QMessageBox.information(self, "Compatibilidad", "\n".join(notes))

        return fixed

    def _build_ffmpeg_options(self, opts):
        vf_parts = []

        denoise_value = self._get_adjustment_value("denoise")
        if denoise_value is not None:
            level = max(1.0, int(denoise_value) / 3.0)
            vf_parts.append(f"hqdn3d={level}:{level}:{level/2}:{level/2}")

        white_balance_value = self._get_adjustment_value("white_balance")
        if white_balance_value is not None:
            wb = (int(white_balance_value) / 100.0)
            if abs(wb) > 0.01:
                rs = max(-0.7, min(0.7, wb * 0.35))
                bs = max(-0.7, min(0.7, -wb * 0.35))
                vf_parts.append(f"colorbalance=rs={rs:.3f}:bs={bs:.3f}")

        brightness_value = self._get_adjustment_value("brightness")
        contrast_value = self._get_adjustment_value("contrast")
        color_value = self._get_adjustment_value("color")
        if brightness_value is not None or contrast_value is not None or color_value is not None:
            brightness = ((int(brightness_value) if brightness_value is not None else 0) / 100.0)
            contrast = 1.0 + ((int(contrast_value) if contrast_value is not None else 0) / 100.0)
            saturation = 1.0 + ((int(color_value) if color_value is not None else 0) / 100.0)
            vf_parts.append(
                f"eq=brightness={max(-1.0, min(1.0, brightness)):.3f}:"
                f"contrast={max(0.2, contrast):.3f}:"
                f"saturation={max(0.0, saturation):.3f}"
            )

        tone_value = self._get_adjustment_value("tone")
        tone = (int(tone_value) / 100.0) if tone_value is not None else 0.0
        if abs(tone) > 0.01:
            rs = max(-0.9, min(0.9, tone * 0.5))
            bs = max(-0.9, min(0.9, -tone * 0.5))
            vf_parts.append(f"colorbalance=rs={rs:.3f}:bs={bs:.3f}")

        sharpen_value = self._get_adjustment_value("sharpen")
        sharpen = (int(sharpen_value) / 100.0) if sharpen_value is not None else 0.0
        if sharpen > 0:
            amount = 3.0 + sharpen * 4.0
            vf_parts.append(f"unsharp=5:5:{amount:.2f}:3:3:0.0")

        source_w = self.source_width if self.source_width > 0 else 1920
        source_h = self.source_height if self.source_height > 0 else 1080
        preview_scale = self._get_resolution_factor(source_w, source_h)
        if preview_scale > 1.0:
            vf_parts.append(f"scale=iw*{preview_scale}:ih*{preview_scale}:flags=lanczos")

        scale = None
        if opts["resolution"] != "Original":
            scale = opts["resolution"]

        acodec = opts["acodec"]
        abitrate = "192k"
        if acodec == "libopus":
            abitrate = "160k"

        video_args = self._build_video_encoder_args(opts)

        return {
            "vf": ",".join(vf_parts) if vf_parts else "null",
            "video_args": video_args,
            "acodec": acodec,
            "abitrate": abitrate,
            "scale": scale,
            "threads": int(self.hardware_profile.get("ffmpeg_threads", max(1, os.cpu_count() or 1))),
            "priority": opts.get("priority", "Normal"),
        }

    def _build_video_encoder_args(self, opts):
        accel = opts["accel"]
        vcodec = opts["vcodec"]
        preset = opts["preset"]
        crf = str(opts["crf"])

        if vcodec == "libvpx-vp9":
            if accel != "CPU":
                QMessageBox.information(self, "GPU", "VP9 se procesara en CPU para compatibilidad.")
            return ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", crf, "-deadline", "good"]

        if accel == "NVIDIA NVENC":
            if vcodec == "libx265":
                return ["-c:v", "hevc_nvenc", "-preset", "p5", "-cq", crf]
            return ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", crf]

        if accel == "Intel QSV":
            if vcodec == "libx265":
                return ["-c:v", "hevc_qsv", "-preset", "medium", "-global_quality", crf]
            return ["-c:v", "h264_qsv", "-preset", "medium", "-global_quality", crf]

        if accel == "AMD AMF":
            if vcodec == "libx265":
                return ["-c:v", "hevc_amf", "-quality", "quality"]
            return ["-c:v", "h264_amf", "-quality", "quality"]

        return ["-c:v", vcodec, "-preset", preset, "-crf", crf]

    def _on_export_progress(self, value, status, eta):
        if self.progress_dialog is None:
            return
        self.progress_dialog.progress.setValue(value)
        self.progress_dialog.lbl_status.setText(status)
        self.progress_dialog.lbl_eta.setText(eta)

    def _on_export_done(self, output_path):
        if self.progress_dialog is not None:
            self.progress_dialog.lbl_status.setText("Exportacion completada")
            self.progress_dialog.lbl_eta.setText("ETA: 0s")
            self.progress_dialog.btn_close.setEnabled(True)
            self.progress_dialog.btn_cancel.setEnabled(False)
        self.current_export_output_path = ""
        QMessageBox.information(self, "Listo", f"Video guardado en:\n{output_path}")

    def _on_export_error(self, message):
        if self.progress_dialog is not None:
            self.progress_dialog.lbl_status.setText("Error al exportar")
            self.progress_dialog.lbl_eta.setText(message)
            self.progress_dialog.btn_close.setEnabled(True)
            self.progress_dialog.btn_cancel.setEnabled(False)
        self.current_export_output_path = ""
        QMessageBox.critical(self, "Error", message)

    def _on_export_cancelled(self):
        self._cleanup_partial_export_file()
        if self.progress_dialog is not None:
            self.progress_dialog.lbl_status.setText("Exportacion cancelada")
            self.progress_dialog.lbl_eta.setText("Proceso detenido por el usuario")
            self.progress_dialog.btn_close.setEnabled(True)
            self.progress_dialog.btn_cancel.setEnabled(False)
        self.current_export_output_path = ""
        QMessageBox.information(self, "Cancelado", "La exportacion fue cancelada.")

    def _cancel_export(self):
        if self.export_worker is not None and self.export_worker.is_alive():
            self.progress_dialog.lbl_status.setText("Cancelando...")
            self.progress_dialog.btn_cancel.setEnabled(False)
            self.export_worker.cancel()

    def _detect_available_acceleration(self):
        accels = ["CPU"]
        try:
            result = subprocess.run(
                ["ffmpeg", "-hide_banner", "-encoders"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            text = (result.stdout or "") + "\n" + (result.stderr or "")
            low = text.lower()
            if "h264_nvenc" in low or "hevc_nvenc" in low:
                accels.append("NVIDIA NVENC")
            if "h264_qsv" in low or "hevc_qsv" in low:
                accels.append("Intel QSV")
            if "h264_amf" in low or "hevc_amf" in low:
                accels.append("AMD AMF")
        except Exception:
            pass

        self.available_accels = accels
        self.lbl_accel.setText(f"Aceleracion detectada: {', '.join(accels)}")

    def _on_scenes_ready(self, payload):
        if not hasattr(self, "combo_scenes"):
            return
        if not isinstance(payload, dict):
            return

        if payload.get("video_path") != self.video_path:
            return

        scene_items = payload.get("scenes", [])
        self.combo_scenes.blockSignals(True)
        self.combo_scenes.clear()
        self.btn_refresh_scenes.setEnabled(True)

        if not scene_items:
            self.combo_scenes.addItem("Sin escenas detectadas")
            self.scene_markers = []
            self.sld_timeline.clearMarkers()
            self.combo_scenes.blockSignals(False)
            return

        self.combo_scenes.addItem("Selecciona una escena")
        for frame_idx, thumb_data, label in scene_items:
            if thumb_data:
                pix = QPixmap()
                pix.loadFromData(thumb_data)
                icon = QIcon(pix)
                self.combo_scenes.addItem(icon, f"Escena {label}", frame_idx)
            else:
                self.combo_scenes.addItem(f"Escena {label}", frame_idx)

        self.scene_markers = [int(frame_idx) for frame_idx, _, _ in scene_items]
        self.sld_timeline.setMarkers(self.scene_markers)
        self.sld_timeline.setSelectedMarker(None)
        self.combo_scenes.setCurrentIndex(0)
        self.combo_scenes.blockSignals(False)

    def _refresh_scene_detection(self):
        if not hasattr(self, "combo_scenes"):
            return
        if not self.video_path or self.total_frames <= 0:
            return

        self.combo_scenes.blockSignals(True)
        self.combo_scenes.clear()
        self.combo_scenes.addItem("Detectando escenas...")
        self.combo_scenes.blockSignals(False)
        self.sld_timeline.clearMarkers()
        self.btn_refresh_scenes.setEnabled(False)

        self.scene_worker = SceneDetectWorker(
            self.video_path,
            self.total_frames,
            self.fps,
            self.spin_scene_threshold.value(),
            self.signals,
        )
        self.scene_worker.start()

    def _on_scene_threshold_changed(self, _value):
        if not hasattr(self, "spin_scene_threshold") or not hasattr(self, "combo_scene_preset"):
            return
        if not self.updating_scene_preset:
            preset_by_threshold = {
                24: "Baja",
                18: "Media",
                12: "Alta",
            }
            detected = preset_by_threshold.get(self.spin_scene_threshold.value(), "Manual")
            if self.combo_scene_preset.currentText() != detected:
                self.combo_scene_preset.blockSignals(True)
                self.combo_scene_preset.setCurrentText(detected)
                self.combo_scene_preset.blockSignals(False)

        if self.video_path:
            self._refresh_scene_detection()

    def _on_scene_preset_changed(self, preset):
        if not hasattr(self, "spin_scene_threshold"):
            return
        threshold_by_preset = {
            "Baja": 24,
            "Media": 18,
            "Alta": 12,
        }

        if preset == "Manual":
            return

        new_threshold = threshold_by_preset.get(preset)
        if new_threshold is None:
            return

        self.updating_scene_preset = True
        self.spin_scene_threshold.blockSignals(True)
        self.spin_scene_threshold.setValue(new_threshold)
        self.spin_scene_threshold.blockSignals(False)
        self.updating_scene_preset = False

        if self.video_path:
            self._refresh_scene_detection()

    def _cleanup_partial_export_file(self):
        path = self.current_export_output_path
        if not path:
            return
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass

    def _jump_to_scene(self, index):
        if not hasattr(self, "combo_scenes"):
            return
        if index <= 0:
            self.sld_timeline.setSelectedMarker(None)
            return
        data = self.combo_scenes.itemData(index)
        if data is None:
            self.sld_timeline.setSelectedMarker(None)
            return
        try:
            frame_idx = int(data)
        except Exception:
            self.sld_timeline.setSelectedMarker(None)
            return
        self.sld_timeline.setSelectedMarker(frame_idx)
        self._seek_and_render(frame_idx)

    def _toggle_play(self):
        if self.cap is None:
            return
        self.is_playing = not self.is_playing
        if self.is_playing:
            interval = int(max(15, min(60, 1000 / max(1.0, self.fps))))
            self.timer.start(interval)
            self.btn_play.setText("Pausar")
        else:
            self.timer.stop()
            self.btn_play.setText("Reproducir")

    def _on_timeline_pressed(self):
        self.was_playing_before_seek = self.is_playing
        if self.is_playing:
            self._toggle_play()

    def _on_timeline_released(self):
        self._seek_and_render(self.sld_timeline.value())
        if self.was_playing_before_seek and not self.is_playing:
            self._toggle_play()

    def _on_timeline_moved(self, value):
        self._seek_and_render(value)

    def _seek_and_render(self, frame_index):
        if self.cap is None:
            return
        safe_idx = max(0, min(frame_index, max(0, self.total_frames - 1)))
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, safe_idx)
        ok, frame = self._safe_read_frame()
        if not ok:
            return
        self.current_frame_raw = frame.copy()
        processed = self._apply_filters(self.current_frame_raw.copy())
        self._set_preview(self.lbl_preview_original, self.current_frame_raw)
        self._set_preview(self.lbl_preview_processed, processed)
        current = max(0, int(self.cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1)
        self._update_timeline_ui(current)

    def _safe_read_frame(self, retries=3):
        """Intenta leer un frame y reintenta para saltar frames corruptos de H.264."""
        if self.cap is None:
            return False, None

        for _ in range(max(1, retries)):
            ok, frame = self.cap.read()
            if ok:
                return True, frame
        return False, None

    def _update_timeline_ui(self, frame_index):
        safe_idx = max(0, min(frame_index, max(0, self.total_frames - 1)))
        self._refresh_timeline_window(safe_idx)
        self.sld_timeline.blockSignals(True)
        self.sld_timeline.setValue(safe_idx)
        self.sld_timeline.blockSignals(False)
        current_time = safe_idx / max(1.0, self.fps)
        total_time = self.duration
        self.lbl_time.setText(f"{self._fmt_time(current_time)} / {self._fmt_time(total_time)}")

    def _on_timeline_zoom_changed(self, value):
        if not hasattr(self, "lbl_zoom"):
            return
        self.timeline_zoom_factor = max(1.0, value / 10.0)
        self.lbl_zoom.setText(f"Zoom x{self.timeline_zoom_factor:.1f}")
        center = self.sld_timeline.value()
        self._refresh_timeline_window(center)

    def _refresh_timeline_window(self, center_frame):
        if self.total_frames <= 1:
            self.sld_timeline.setTimelineBounds(0, 0)
            self.sld_timeline.setRange(0, 0)
            self.sld_timeline.setTickInterval(1)
            self.sld_timeline.clearThumbnails()
            return

        center = max(0, min(int(center_frame), self.total_frames - 1))
        zoom = max(1.0, float(self.timeline_zoom_factor))
        window_size = max(60, int(self.total_frames / zoom))
        half = window_size // 2

        start = max(0, center - half)
        end = min(self.total_frames - 1, start + window_size)
        if end - start < window_size:
            start = max(0, end - window_size)

        self.sld_timeline.blockSignals(True)
        self.sld_timeline.setRange(start, end)
        tick = max(1, int((end - start) / 10))
        self.sld_timeline.setTickInterval(tick)
        self.sld_timeline.setSingleStep(max(1, int((end - start) / 100)))
        self.sld_timeline.setPageStep(max(1, int((end - start) / 12)))
        self.sld_timeline.blockSignals(False)

    @staticmethod
    def _fmt_time(seconds):
        total = int(max(0, seconds))
        m, s = divmod(total, 60)
        h, m = divmod(m, 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def _connect_manual_control_events(self):
        # Los ajustes se conectan al crearse en _create_adjustment/_create_resolution_adjustment.
        return

    def _mark_profile_custom(self, *_):
        if self.applying_profile:
            return
        if self.combo_profile.currentText() != "Personalizado":
            self.combo_profile.blockSignals(True)
            self.combo_profile.setCurrentText("Personalizado")
            self.combo_profile.blockSignals(False)

    def _apply_profile(self, profile_name):
        if profile_name == "Personalizado":
            return

        presets = {
            "Automatico": {
                "resolution": {"enabled": False, "auto": True, "value": "720p"},
                "denoise": {"enabled": False, "auto": True, "value": 14},
                "white_balance": {"enabled": False, "auto": True, "value": 6},
                "brightness": {"enabled": False, "auto": True, "value": 8},
                "contrast": {"enabled": False, "auto": True, "value": 12},
                "tone": {"enabled": False, "auto": True, "value": 6},
                "color": {"enabled": False, "auto": True, "value": 10},
                "sharpen": {"enabled": False, "auto": True, "value": 28},
            },
            "Suave": {
                "resolution": {"enabled": False, "auto": True, "value": "720p"},
                "denoise": {"enabled": False, "auto": True, "value": 14},
                "white_balance": {"enabled": True, "auto": False, "value": 4},
                "brightness": {"enabled": True, "auto": False, "value": 6},
                "contrast": {"enabled": True, "auto": False, "value": 8},
                "tone": {"enabled": False, "auto": False, "value": 0},
                "color": {"enabled": True, "auto": False, "value": 6},
                "sharpen": {"enabled": True, "auto": False, "value": 12},
            },
            "Cine": {
                "resolution": {"enabled": True, "auto": False, "value": "1080p"},
                "denoise": {"enabled": True, "auto": True, "value": 14},
                "white_balance": {"enabled": True, "auto": False, "value": -8},
                "brightness": {"enabled": False, "auto": False, "value": 0},
                "contrast": {"enabled": True, "auto": False, "value": 18},
                "tone": {"enabled": True, "auto": False, "value": 14},
                "color": {"enabled": True, "auto": False, "value": -6},
                "sharpen": {"enabled": True, "auto": False, "value": 22},
            },
            "Nitido": {
                "resolution": {"enabled": True, "auto": False, "value": "1440p"},
                "denoise": {"enabled": False, "auto": False, "value": 6},
                "white_balance": {"enabled": False, "auto": False, "value": 0},
                "brightness": {"enabled": False, "auto": False, "value": 0},
                "contrast": {"enabled": True, "auto": False, "value": 12},
                "tone": {"enabled": False, "auto": False, "value": 0},
                "color": {"enabled": True, "auto": False, "value": 10},
                "sharpen": {"enabled": True, "auto": False, "value": 52},
            },
            "Restauracion": {
                "resolution": {"enabled": True, "auto": False, "value": "2160p"},
                "denoise": {"enabled": True, "auto": False, "value": 26},
                "white_balance": {"enabled": True, "auto": False, "value": 10},
                "brightness": {"enabled": True, "auto": False, "value": 10},
                "contrast": {"enabled": True, "auto": False, "value": 16},
                "tone": {"enabled": True, "auto": False, "value": -4},
                "color": {"enabled": True, "auto": False, "value": 8},
                "sharpen": {"enabled": True, "auto": False, "value": 34},
            },
        }

        values = presets.get(profile_name)
        if not values:
            return

        self.applying_profile = True

        for key, cfg in values.items():
            adj = self.adjustments.get(key)
            if not adj:
                continue

            is_auto = bool(cfg.get("auto", False))
            is_custom = bool(cfg.get("enabled", False))
            if is_auto and is_custom:
                is_custom = False

            adj["enabled"].setChecked(is_custom)
            adj["auto"].setChecked(is_auto)

            if adj["kind"] == "slider":
                adj["slider"].setValue(int(cfg.get("value", adj["auto_value"])))
            else:
                adj["combo"].setCurrentText(str(cfg.get("value", adj["auto_value"])))

            self._update_single_adjustment_state(adj)

        self.applying_profile = False

        if self.cap is not None:
            self._seek_and_render(self.sld_timeline.value())

    def closeEvent(self, event):
        self.timer.stop()
        if self.cap is not None:
            self.cap.release()
        self.current_frame_raw = None
        if self.export_worker is not None and self.export_worker.is_alive():
            self.export_worker.cancel()
            self._cleanup_partial_export_file()
        if self.progress_dialog is not None and self.progress_dialog.isVisible():
            self.progress_dialog.close()
        super().closeEvent(event)
