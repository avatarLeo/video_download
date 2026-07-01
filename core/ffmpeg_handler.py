import subprocess
import os
import shutil


def check_ffmpeg():
    """Verifica se ffmpeg está instalado no sistema."""
    return shutil.which("ffmpeg") is not None


def merge_video_audio(video_path, audio_path, output_path):
    """Faz merge de vídeo e áudio usando ffmpeg."""
    cmd = [
        "ffmpeg", "-i", video_path, "-i", audio_path,
        "-c:v", "copy", "-c:a", "aac",
        "-strict", "experimental",
        "-y", output_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Erro no merge: {result.stderr}")
    return output_path


def convert_to_mp3(audio_path, output_path):
    """Converte áudio para MP3 usando ffmpeg."""
    cmd = [
        "ffmpeg", "-i", audio_path,
        "-codec:a", "libmp3lame", "-qscale:a", "2",
        "-y", output_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Erro na conversão: {result.stderr}")
    return output_path


def cleanup_temp_files(*paths):
    """Remove arquivos temporários."""
    for path in paths:
        if path and os.path.exists(path):
            os.remove(path)
