#!/usr/bin/env bash
# Pinger - Linux tek dosya (Nuitka). Cikti: dist/linux/pinger
set -e
cd "$(dirname "$0")/../src"
python3 -m pip install --upgrade nuitka ordered-set zstandard PySide6
rm -rf ../dist/linux
python3 -m nuitka --onefile --enable-plugin=pyside6 --assume-yes-for-downloads \
    --noinclude-qt-translations --remove-output \
    --output-dir=../dist/linux --output-filename=pinger main.py
echo "Tamam: dist/linux/pinger"
