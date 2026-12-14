#!/usr/bin/env bash
# Pinger - Linux tek dosya (Nuitka): normal + manager. Cikti: dist/linux/pinger, dist/linux/pinger-manager
set -e
cd "$(dirname "$0")/../src"
python3 -m pip install --upgrade nuitka ordered-set zstandard PySide6
rm -rf ../dist/linux
python3 -m nuitka --onefile --enable-plugin=pyside6 --assume-yes-for-downloads \
    --noinclude-qt-translations --remove-output \
    --output-dir=../dist/linux --output-filename=pinger main.py
python3 -m nuitka --onefile --enable-plugin=pyside6 --assume-yes-for-downloads \
    --noinclude-qt-translations --remove-output \
    --output-dir=../dist/linux --output-filename=pinger-manager manager.py
echo "Tamam: dist/linux/pinger + dist/linux/pinger-manager"
