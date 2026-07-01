import os
import re
from datetime import timedelta

from pytubefix import YouTube
from pytubefix.exceptions import VideoUnavailable, PytubeFixError


def sanitize_filename(name):
    return re.sub(r'[<>:"/\\|?*]', '', name).strip() or "video"


def fetch_video(url):
    try:
        yt = YouTube(url)
        return yt
    except VideoUnavailable:
        raise ValueError("Vídeo não disponível ou link inválido.")
    except PytubeFixError as e:
        raise ValueError(f"Erro ao acessar o vídeo: {str(e)}")


def format_duration(seconds):
    return str(timedelta(seconds=int(seconds)))


def get_thumbnail_url(yt):
    return yt.thumbnail_url


def get_streams_info(yt):
    streams = []

    for s in yt.streams.filter(progressive=True, file_extension="mp4"):
        streams.append({
            "type": "progressive",
            "itag": s.itag,
            "quality": s.resolution,
            "fps": getattr(s, "fps", None),
            "mime_type": s.mime_type,
            "file_size": s.filesize,
            "label": f"Vídeo {s.resolution} (progressive)",
            "requires_ffmpeg": False,
            "stream": s,
        })

    for s in yt.streams.filter(adaptive=True, only_video=True, file_extension="mp4"):
        streams.append({
            "type": "adaptive_video",
            "itag": s.itag,
            "quality": s.resolution,
            "fps": getattr(s, "fps", None),
            "mime_type": s.mime_type,
            "file_size": s.filesize,
            "label": f"Vídeo {s.resolution} ({getattr(s, 'fps', '30')}fps, requer ffmpeg)",
            "requires_ffmpeg": True,
            "stream": s,
        })

    for s in yt.streams.filter(only_audio=True):
        ext = s.subtype
        abr = getattr(s, "abr", "unknown")
        streams.append({
            "type": "audio",
            "itag": s.itag,
            "quality": abr,
            "fps": None,
            "mime_type": s.mime_type,
            "file_size": s.filesize,
            "label": f"Áudio {abr} ({ext})",
            "requires_ffmpeg": False,
            "stream": s,
        })

    return streams


def _make_progress_callback(progress_signal):
    """Cria callback de progresso do pytubefix que emite via signal."""
    def callback(stream, chunk, bytes_remaining):
        total = stream.filesize
        downloaded = total - bytes_remaining
        percent = int((downloaded / total) * 100) if total > 0 else 0
        progress_signal.emit(percent)
    return callback


class StreamDownloader:

    def __init__(self, yt, output_dir="downloads", progress_signal=None):
        self.yt = yt
        self.output_dir = output_dir
        self.progress_signal = progress_signal
        self._canceled = False

    def cancel(self):
        self._canceled = True

    def _check_canceled(self):
        if self._canceled:
            raise InterruptedError("Download cancelado.")

    def _download_stream(self, stream, filename):
        """Baixa uma stream registrando callback de progresso."""
        if self.progress_signal:
            self.yt.register_on_progress_callback(
                _make_progress_callback(self.progress_signal)
            )

        self._check_canceled()
        stream.download(
            output_path=self.output_dir,
            filename=filename,
            skip_existing=False,
            max_retries=3,
        )

    def download_single(self, stream_info, filename=None):
        self._check_canceled()

        stream = stream_info["stream"]
        title = sanitize_filename(self.yt.title)
        quality_tag = stream_info.get("quality", "media")
        ext = stream.subtype or "mp4"

        if filename is None:
            filename = f"{title} - {quality_tag}.{ext}"

        self._download_stream(stream, filename)
        return os.path.join(self.output_dir, filename)

    def download_and_merge(self, video_info, audio_info, filename=None):
        from core.ffmpeg_handler import merge_video_audio, cleanup_temp_files

        self._check_canceled()

        title = sanitize_filename(self.yt.title)
        quality_tag = video_info.get("quality", "video")
        if filename is None:
            filename = f"{title} - {quality_tag}.mp4"

        output_path = os.path.join(self.output_dir, filename)
        video_path = None
        audio_path = None

        try:
            video_path = self.download_single(
                video_info, filename=f"_temp_v_{title}.mp4"
            )
            self._check_canceled()

            audio_path = self.download_single(
                audio_info, filename=f"_temp_a_{title}.m4a"
            )
            self._check_canceled()

            if self.progress_signal:
                self.progress_signal.emit(95)

            merge_video_audio(video_path, audio_path, output_path)

            if self.progress_signal:
                self.progress_signal.emit(100)

            return output_path

        finally:
            cleanup_temp_files(video_path, audio_path)

    def download_audio_as_mp3(self, audio_info, filename=None):
        from core.ffmpeg_handler import convert_to_mp3, cleanup_temp_files

        self._check_canceled()

        title = sanitize_filename(self.yt.title)
        quality_tag = audio_info.get("quality", "audio")
        if filename is None:
            filename = f"{title} - {quality_tag}.mp3"

        output_path = os.path.join(self.output_dir, filename)
        temp_path = None

        try:
            temp_path = self.download_single(
                audio_info, filename=f"_temp_{title}.m4a"
            )
            self._check_canceled()

            if self.progress_signal:
                self.progress_signal.emit(90)

            convert_to_mp3(temp_path, output_path)

            if self.progress_signal:
                self.progress_signal.emit(100)

            return output_path

        finally:
            cleanup_temp_files(temp_path)
