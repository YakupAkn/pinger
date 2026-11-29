#!/usr/bin/env bash
# Pinger Linux kurulum (kullanici bazli, root gerekmez). Kaldirmak icin: ./install.sh --kaldir
set -e
KOK="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$HOME/.local/bin"; APP="$HOME/.local/share/applications"
if [ "$1" = "--kaldir" ]; then
    rm -f "$BIN/pinger" "$APP/pinger.desktop" "$HOME/.config/autostart/pinger.desktop"
    rm -rf "$HOME/.local/share/pinger-app"
    echo "Pinger kaldirildi (kayitlar ~/.local/share/Pinger icinde duruyor)."; exit 0
fi
mkdir -p "$BIN" "$APP"
if [ -f "$KOK/dist/linux/pinger" ]; then            # derlenmis tek dosya varsa onu kur
    install -m755 "$KOK/dist/linux/pinger" "$BIN/pinger"
else                                                # yoksa kaynak + sanal ortam
    D="$HOME/.local/share/pinger-app"; mkdir -p "$D"
    cp "$KOK"/src/*.py "$D/"
    python3 -m venv "$D/venv"; "$D/venv/bin/pip" install -q PySide6-Essentials
    printf '#!/bin/sh\nexec "%s/venv/bin/python" "%s/main.py" "$@"\n' "$D" "$D" > "$BIN/pinger"
    chmod +x "$BIN/pinger"
fi
cat > "$APP/pinger.desktop" <<D
[Desktop Entry]
Type=Application
Name=Pinger
Comment=Ağ gecikme ve kesinti izleyici
Exec=$BIN/pinger
Terminal=false
Categories=Network;Monitor;
D
echo "Kuruldu: $BIN/pinger (uygulama menusunde 'Pinger')"
