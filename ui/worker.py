from PyQt6.QtCore import QObject, pyqtSignal


class DownloadWorker(QObject):
    progress = pyqtSignal(int)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, downloader, stream_info, mode="single", audio_info=None):
        super().__init__()
        self.downloader = downloader
        self.stream_info = stream_info
        self.mode = mode
        self.audio_info = audio_info

    def run(self):
        try:
            self.downloader.progress_signal = self.progress

            if self.mode == "single":
                path = self.downloader.download_single(self.stream_info)
            elif self.mode == "merge":
                path = self.downloader.download_and_merge(
                    self.stream_info, self.audio_info
                )
            elif self.mode == "mp3":
                path = self.downloader.download_audio_as_mp3(self.stream_info)
            else:
                raise ValueError(f"Modo desconhecido: {self.mode}")

            self.finished.emit(path)

        except InterruptedError:
            self.finished.emit("")
        except Exception as e:
            self.error.emit(str(e))
