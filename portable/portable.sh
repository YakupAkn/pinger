#!/usr/bin/env bash
# Pinger - Linux portable paket: dist/pinger-portable-linux.tar.gz
# Icinde pinger + portable.txt var; veriler dosyanin yanindaki "pinger-veri" klasorunde tutulur.
set -e
KOK="$(cd "$(dirname "$0")/.." && pwd)"; cd "$KOK"
[ -f dist/linux/pinger ] || bash linux/build.sh
rm -rf dist/portable-linux && mkdir -p dist/portable-linux/Pinger
install -m755 dist/linux/pinger dist/portable-linux/Pinger/pinger
echo "Portable mod: veriler bu klasorde tutulur." > dist/portable-linux/Pinger/portable.txt
tar -C dist/portable-linux -czf dist/pinger-portable-linux.tar.gz Pinger
echo "Tamam: dist/pinger-portable-linux.tar.gz"
