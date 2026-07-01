import os
import threading

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QComboBox,
    QProgressBar, QMessageBox, QFrame, QSizePolicy,
    QRadioButton, QButtonGroup, QFileDialog,
)
from PyQt6.QtCore import Qt, QThread, QSize, pyqtSignal, QObject
from PyQt6.QtGui import QPixmap, QIcon
import requests

from core import get_resource
from core.downloader import (
    fetch_video, get_streams_info, format_duration,
    get_thumbnail_url, StreamDownloader,
)
from core.ffmpeg_handler import check_ffmpeg
from ui.worker import DownloadWorker


class _UpdateSignal(QObject):
    update_signal = pyqtSignal(str, str, int, str, list)


class _ErrorSignal(QObject):
    error_signal = pyqtSignal(str)


class _ThumbnailSignal(QObject):
    thumb_signal = pyqtSignal(bytes)


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("YouTube Downloader")
        self.setMinimumSize(640, 580)

        self.yt = None
        self.streams_info = []
        self.ffmpeg_available = check_ffmpeg()
        self.download_thread = None
        self.download_worker = None

        self._setup_ui()
        self.setWindowIcon(QIcon(get_resource("img", "icon.png")))

    def _setup_ui(self):
        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(10)

        # URL input
        url_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.search_btn = QPushButton("Buscar")
        self.search_btn.setObjectName("search_btn")
        self.search_btn.clicked.connect(self._on_search)
        url_layout.addWidget(self.url_input, 1)
        url_layout.addWidget(self.search_btn)
        layout.addLayout(url_layout)

        # Thumbnail
        self.thumbnail_label = QLabel()
        self.thumbnail_label.setObjectName("thumbnail_label")
        self.thumbnail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail_label.setFixedHeight(200)
        self.thumbnail_label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        layout.addWidget(self.thumbnail_label)

        # Info labels
        self.title_label = QLabel("Título: --")
        self.title_label.setWordWrap(True)
        self.author_label = QLabel("Autor: --")
        self.duration_label = QLabel("Duração: --")
        layout.addWidget(self.title_label)
        layout.addWidget(self.author_label)
        layout.addWidget(self.duration_label)

        # Separator
        line = QFrame()
        line.setObjectName("separator")
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # Format selector
        format_layout = QHBoxLayout()
        format_layout.addWidget(QLabel("Formato:"))
        self.format_combo = QComboBox()
        self.format_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        format_layout.addWidget(self.format_combo, 1)
        layout.addLayout(format_layout)

        # Audio format toggle (MP3 / M4A)
        audio_format_layout = QHBoxLayout()
        audio_format_layout.addWidget(QLabel("Áudio:"))
        self.audio_group = QButtonGroup(self)
        self.audio_m4a_radio = QRadioButton("M4A (original)")
        self.audio_m4a_radio.setChecked(True)
        self.audio_mp3_radio = QRadioButton("MP3")
        if not self.ffmpeg_available:
            self.audio_mp3_radio.setEnabled(False)
            self.audio_mp3_radio.setToolTip("Requer ffmpeg")
        self.audio_group.addButton(self.audio_m4a_radio)
        self.audio_group.addButton(self.audio_mp3_radio)
        audio_format_layout.addWidget(self.audio_m4a_radio)
        audio_format_layout.addWidget(self.audio_mp3_radio)
        audio_format_layout.addStretch()
        self.audio_format_widget = QWidget()
        self.audio_format_widget.setLayout(audio_format_layout)
        self.audio_format_widget.setVisible(False)
        layout.addWidget(self.audio_format_widget)

        # FFmpeg status
        self.ffmpeg_label = QLabel(
            "FFmpeg: disponível" if self.ffmpeg_available
            else "FFmpeg: não encontrado (opções 1080p/4K/MP3 desabilitadas)"
        )
        self.ffmpeg_label.setObjectName("ffmpeg_label")
        layout.addWidget(self.ffmpeg_label)

        # Destination directory
        dest_layout = QHBoxLayout()
        dest_layout.addWidget(QLabel("Destino:"))
        self.dest_input = QLineEdit(f"/home/{os.getenv('USER')}/Downloads")
        dest_layout.addWidget(self.dest_input, 1)
        self.dest_btn = QPushButton("...")
        self.dest_btn.setObjectName("dest_btn")
        self.dest_btn.setFixedWidth(40)
        self.dest_btn.clicked.connect(self._on_select_dest)
        dest_layout.addWidget(self.dest_btn)
        layout.addLayout(dest_layout)

        # Download button + progress
        dl_layout = QHBoxLayout()
        self.download_btn = QPushButton("Download")
        self.download_btn.setObjectName("download_btn")
        self.download_btn.setEnabled(False)
        self.download_btn.clicked.connect(self._on_download)
        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setObjectName("cancel_btn")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel)
        dl_layout.addWidget(self.download_btn)
        dl_layout.addWidget(self.cancel_btn)
        layout.addLayout(dl_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("Pronto.")
        self.status_label.setObjectName("status_label")
        layout.addWidget(self.status_label)

        layout.addStretch()

    def _on_search(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "Aviso", "Insira um link do YouTube.")
            return

        self._set_ui_enabled(False)
        self.status_label.setText("Buscando informações do vídeo...")
        self.progress_bar.setValue(0)
        self.thumbnail_label.clear()
        self.format_combo.clear()

        # Run fetch in thread to avoid blocking UI
        def search_thread():
            try:
                yt = fetch_video(url)
                streams = get_streams_info(yt)
                thumb_url = get_thumbnail_url(yt)
                title = yt.title
                author = yt.author
                duration = yt.length
                self.yt = yt
                self.streams_info = streams
                self._update_ui.update_signal.emit(
                    title, author, duration, thumb_url, streams
                )
                # Download thumbnail in background thread
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                }
                resp = requests.get(thumb_url, headers=headers, timeout=15)
                if resp.status_code == 200:
                    self._thumb_loader.thumb_signal.emit(resp.content)
                else:
                    self._thumb_loader.thumb_signal.emit(b"")
            except Exception as e:
                self._show_error.error_signal.emit(str(e))

        self._update_ui = _UpdateSignal()
        self._update_ui.update_signal.connect(self._populate_ui)
        self._show_error = _ErrorSignal()
        self._show_error.error_signal.connect(self._handle_search_error)
        self._thumb_loader = _ThumbnailSignal()
        self._thumb_loader.thumb_signal.connect(self._set_thumbnail)

        t = threading.Thread(target=search_thread, daemon=True)
        t.start()

    def _populate_ui(self, title, author, duration, thumb_url, streams):
        self.title_label.setText(f"Título: {title}")
        self.author_label.setText(f"Autor: {author}")
        self.duration_label.setText(f"Duração: {format_duration(duration)}")

        # Populate combo
        self.format_combo.clear()
        has_enabled = False
        for s in streams:
            if s["requires_ffmpeg"] and not self.ffmpeg_available:
                self.format_combo.addItem(s["label"])
                idx = self.format_combo.count() - 1
                self.format_combo.model().item(idx).setEnabled(False)
            else:
                self.format_combo.addItem(s["label"])
                has_enabled = True

        if not has_enabled:
            self.format_combo.addItem("Nenhuma stream disponível")

        self.download_btn.setEnabled(has_enabled)
        self._set_ui_enabled(True)
        self.status_label.setText("Pronto. Selecione o formato e clique Download.")

        self.audio_format_widget.setVisible(False)
        try:
            self.format_combo.currentIndexChanged.disconnect()
        except TypeError:
            pass
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)

    def _handle_search_error(self, msg):
        QMessageBox.critical(self, "Erro", msg)
        self._set_ui_enabled(True)
        self.status_label.setText("Erro ao buscar vídeo.")

    def _set_thumbnail(self, data):
        pixmap = QPixmap()
        if pixmap.loadFromData(data):
            scaled = pixmap.scaled(
                600, 200,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.thumbnail_label.setPixmap(scaled)
        else:
            self.thumbnail_label.setText("(Thumbnail indisponível)")

    def _on_format_changed(self, index):
        if 0 <= index < len(self.streams_info):
            is_audio = self.streams_info[index]["type"] == "audio"
            self.audio_format_widget.setVisible(is_audio)

    def _on_select_dest(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Selecionar pasta de destino",
            self.dest_input.text() or f"/home/{os.getenv('USER')}/Downloads",
        )
        if folder:
            self.dest_input.setText(folder)

    def _on_download(self):
        idx = self.format_combo.currentIndex()
        if idx < 0 or idx >= len(self.streams_info):
            return

        info = self.streams_info[idx]
        self._set_ui_enabled(False)
        self.download_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Preparando download...")

        output_dir = self.dest_input.text().strip() or f"/home/{os.getenv('USER')}/Downloads"
        os.makedirs(output_dir, exist_ok=True)

        downloader = StreamDownloader(
            self.yt,
            output_dir=output_dir,
        )

        # Determine download mode
        if info["type"] == "audio":
            if self.audio_mp3_radio.isChecked() and self.ffmpeg_available:
                mode = "mp3"
            else:
                mode = "single"
        elif info["type"] == "adaptive_video" and self.ffmpeg_available:
            mode = "merge"
        else:
            mode = "single"

        audio_info = None
        if mode == "merge":
            # Find best audio stream
            audio_streams = [
                s for s in self.streams_info
                if s["type"] == "audio"
            ]
            if audio_streams:
                # Pick highest bitrate audio
                audio_streams.sort(
                    key=lambda x: x["stream"].filesize or 0, reverse=True
                )
                audio_info = audio_streams[0]
            else:
                QMessageBox.warning(
                    self, "Aviso",
                    "Stream de áudio não encontrada para merge."
                )
                self._set_ui_enabled(True)
                return

        self.download_worker = DownloadWorker(
            downloader, info, mode=mode, audio_info=audio_info
        )
        self.download_thread = QThread()
        self.download_worker.moveToThread(self.download_thread)

        self.download_thread.started.connect(self.download_worker.run)
        self.download_worker.progress.connect(self.progress_bar.setValue)
        self.download_worker.finished.connect(self._on_download_finished)
        self.download_worker.error.connect(self._on_download_error)
        self.download_worker.finished.connect(self.download_thread.quit)
        self.download_worker.error.connect(self.download_thread.quit)
        self.download_thread.finished.connect(self._cleanup_thread)

        self.download_thread.start()

    def _on_cancel(self):
        if self.download_worker:
            self.download_worker.downloader.cancel()
            self.status_label.setText("Cancelando...")

    def _on_download_finished(self, path):
        self.cancel_btn.setEnabled(False)
        self.progress_bar.setValue(100)
        if path:
            self.status_label.setText(f"Download concluído: {path}")
            QMessageBox.information(
                self, "Sucesso",
                f"Download concluído!\nSalvo em: {path}"
            )
        else:
            self.status_label.setText("Download cancelado.")
        self._set_ui_enabled(True)
        self.download_btn.setEnabled(len(self.streams_info) > 0)

    def _on_download_error(self, msg):
        self.cancel_btn.setEnabled(False)
        self.status_label.setText("Erro no download.")
        QMessageBox.critical(self, "Erro", f"Falha no download:\n{msg}")
        self._set_ui_enabled(True)
        if self.streams_info:
            self.download_btn.setEnabled(True)

    def _cleanup_thread(self):
        self.download_thread.deleteLater()
        self.download_thread = None
        self.download_worker.deleteLater()
        self.download_worker = None

    def _set_ui_enabled(self, enabled):
        self.url_input.setEnabled(enabled)
        self.search_btn.setEnabled(enabled)
        self.format_combo.setEnabled(enabled)
        if not enabled:
            self.download_btn.setEnabled(False)
        else:
            self.download_btn.setEnabled(len(self.streams_info) > 0)

    def closeEvent(self, event):
        if self.download_worker:
            self.download_worker.downloader.cancel()
        event.accept()

