# yt-downloader

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

**Build .deb** (requires `debhelper`, `dh-virtualenv`, `python3-dev`, `python3-venv`):

```bash
sudo apt install debhelper dh-virtualenv python3-dev python3-venv python3-virtualenv
dpkg-buildpackage -us -uc
```

## Key facts

- `AGENTS.md` doubles as the package readme (`pyproject.toml:9`). Keep it presentable.
- Installed CLI: `yt-downloader`; dev entry: `python main.py` (uses `sys.path.insert(0, ...)`).
- ffmpeg detection: `shutil.which("ffmpeg")`. Required for adaptive streams (1080p/4K) and MP3 conversion.
- Search runs in `threading.Thread`; download runs in `QThread` via `ui/worker.py`.
- Temporary `_temp_*` files are cleaned up automatically after merge/MP3 workflows.
- UI theme: `core/style.css` (Catppuccin Mocha). Progress bar text uses dark `#1e1e2e` for legibility over the green chunk.
- No tests, no CI/CD, no lint/typecheck configuration. GPL-3.0-or-later.

## Build quirk

`debian/rules` strips ~60 unused PyQt6 modules from the vendored venv (Bluetooth, Qml, Sql, WebEngine, 3D, etc.) to shrink the .deb. If you add a PyQt6 import, verify its module is not being removed.

## Project structure

| Path | Role |
|---|---|
| `core/__main__.py` | Entry point; loads `style.css` + `img/icon.png` via `get_resource()` |
| `core/downloader.py` | pytubefix wrapper: stream listing, `StreamDownloader` (single/merge/MP3 modes) |
| `core/ffmpeg_handler.py` | ffmpeg subprocess calls: merge video+audio, MP3 conversion, temp cleanup |
| `ui/main_window.py` | PyQt6 GUI with dual-thread search/download |
| `ui/worker.py` | `QObject` worker moved to download `QThread` |
| `debian/` | `dh_virtualenv` packaging; `.deb` via `dpkg-buildpackage` |
