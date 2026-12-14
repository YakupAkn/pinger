#!/usr/bin/env bash
# Pinger / Pinger for Manager - Linux portable paketler
set -e
KOK="$(cd "$(dirname "$0")/.." && pwd)"; cd "$KOK"
[ -f dist/linux/pinger ] || bash linux/build.sh
rm -rf dist/portable dist/portable-manager
mkdir -p dist/portable/Pinger dist/portable-manager/PingerManager
install -m755 dist/linux/pinger dist/portable/Pinger/pinger
echo "Portable mod: veriler bu klasorde tutulur." > dist/portable/Pinger/portable.txt
tar -C dist/portable -czf dist/pinger-portable-linux.tar.gz Pinger
if [ -f dist/linux/pinger-manager ]; then
    install -m755 dist/linux/pinger-manager dist/portable-manager/PingerManager/pinger-manager
    echo "Portable mod: veriler bu klasorde tutulur." > dist/portable-manager/PingerManager/portable.txt
    tar -C dist/portable-manager -czf dist/pinger-manager-linux.tar.gz PingerManager
    echo "Tamam: dist/pinger-manager-linux.tar.gz"
fi
echo "Tamam: dist/pinger-portable-linux.tar.gz"
