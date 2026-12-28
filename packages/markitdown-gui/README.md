# markitdown-gui

Cross-platform desktop GUI (Tkinter) for [markitdown](../markitdown) with batch conversion and settings.

## Features
- Add many files or a whole folder, convert them in one batch to `.md`
- Per-file status; a failed file doesn't stop the batch; cancel mid-run
- Settings (persisted to the per-user config dir): output folder, overwrite, plugins, keep data URIs
- Double-click a row to open the source / result; "Open output folder" button

## Run from source
```bash
pip install -e "./packages/markitdown[pdf,docx,pptx,xlsx,xls,outlook,audio-transcription]" -e ./packages/markitdown-gui
python -m markitdown_gui
```

## Build locally
```bash
pip install -e ./packages/markitdown-gui[build]
pyinstaller --noconfirm --windowed --name MarkItDownGUI \
  --collect-all markitdown --collect-all magika --collect-all onnxruntime \
  --copy-metadata markitdown --copy-metadata magika packaging/launcher.py
```
CI (`.github/workflows/gui-build.yml`) builds: Windows installer (Inno Setup), macOS `.dmg` (x64, runs on
Apple Silicon via Rosetta), Linux `.AppImage`. Tag `gui-v*` (e.g. `gui-v0.1.0`; the plain `v*` tags belong to upstream)
publishes them to a GitHub Release.

Installers are unsigned: on macOS use right-click → Open the first time, on Windows SmartScreen → "More info → Run anyway".

## Tests
```bash
pytest packages/markitdown-gui/tests
```
