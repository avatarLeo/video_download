# YouTube Downloader

![License](https://img.shields.io/badge/license-GPL--3.0-blue.svg)

Desktop application for downloading YouTube videos and audio, built with Python and PyQt6.

## Features

- Search videos by URL and browse available formats
- Download progressive streams (video+audio, up to 720p)
- Download adaptive streams (up to 4K, requires ffmpeg)
- Download audio only (M4A or MP3 with ffmpeg)
- Real-time progress bar
- Catppuccin Mocha dark theme

## Installation

### Debian/Ubuntu (.deb)

Download the latest `.deb` from the [releases page](https://github.com/avatarLeo/video_download/releases/download/v1.0.0/yt-downloader_1.0.0-1_amd64.deb) and install:

```bash
sudo dpkg -i yt-downloader_*.deb
sudo apt install -f
```

### From source

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Requirements

- Python 3.10+
- **ffmpeg** (optional, for 1080p/4K video and MP3 conversion):
  ```bash
  sudo apt install ffmpeg
  ```

## Usage

1. Paste a YouTube URL and click "Buscar"
2. Select the desired format from the dropdown
3. Choose destination folder
4. Click "Download"

## Build .deb

```bash
sudo apt install debhelper dh-virtualenv python3-dev python3-venv
dpkg-buildpackage -us -uc
```

## License

GPL-3.0-or-later
