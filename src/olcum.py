"""Ağ ölçümleri: internet için TCP bağlantı süresi, ağ geçidi için ping."""
import re
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QThread, Signal

import wifi

HEDEFLER = (
    ("Cloudflare", "1.1.1.1", 443),
    ("Google", "8.8.8.8", 443),
    ("Quad9", "9.9.9.9", 443),
)
ARALIK = 3.0
_PENCERE_YOK = 0x08000000 if sys.platform == "win32" else 0


def tcp_ms(ip, port, zaman_asimi=2.0):
    """TCP el sıkışma süresi (ms). Başarısızsa None."""
    t = time.perf_counter()
    try:
        s = socket.create_connection((ip, port), timeout=zaman_asimi)
    except OSError:
        return None
    ms = (time.perf_counter() - t) * 1000.0
    try:
        s.close()
    except OSError:
        pass
    return ms


def _calistir(komut, zaman_asimi):
    return subprocess.run(
        komut, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL, text=True, errors="ignore",
        timeout=zaman_asimi, creationflags=_PENCERE_YOK,
    ).stdout


def _gecit_linux():
    """/proc/net/route'tan en düşük metrikli varsayılan ağ geçidi."""
    en_iyi = None
    try:
        with open("/proc/net/route", encoding="ascii") as f:
            next(f, None)
            for satir in f:
                a = satir.split()
                if len(a) < 8 or a[1] != "00000000" or not int(a[3], 16) & 2:
                    continue
                metrik = int(a[6])
                if en_iyi is None or metrik < en_iyi[0]:
                    b = bytes.fromhex(a[2])[::-1]  # küçük-endian hex
                    en_iyi = (metrik, ".".join(str(x) for x in b))
    except (OSError, ValueError):
        return None
    return en_iyi[1] if en_iyi else None


def ag_gecidi():
    """Varsayılan ağ geçidinin IP adresi. Bulunamazsa None."""
    if sys.platform != "win32":
        return _gecit_linux()
    try:
        cikti = _calistir(["route", "print", "-4", "0.0.0.0"], 6)
    except Exception:
        return None
    en_iyi = None
    for satir in cikti.splitlines():
        m = re.match(r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d{1,3}(?:\.\d{1,3}){3})"
                     r"\s+\S+\s+(\d+)\s*$", satir)
        if m:
            metrik = int(m.group(2))
            if en_iyi is None or metrik < en_iyi[0]:
                en_iyi = (metrik, m.group(1))
    return en_iyi[1] if en_iyi else None


def ping_ms(ip, bekleme_ms=1000):
    """ping.exe ile gecikme (ms). Dil bağımsız: 'TTL=' ve '=Nms' aranır."""
    try:
        if sys.platform == "win32":
            komut = ["ping", "-n", "1", "-w", str(bekleme_ms), ip]
        else:
            komut = ["ping", "-n", "-c", "1", "-W", str(max(1, round(bekleme_ms / 1000))), ip]
        cikti = _calistir(komut, bekleme_ms / 1000 + 2)
    except Exception:
        return None
    if not re.search(r"TTL=", cikti, re.I):
        return None
    m = re.search(r"([=<])\s*(\d+(?:[.,]\d+)?)\s*ms", cikti, re.I)
    if not m:
        return None
    return 0.5 if m.group(1) == "<" else float(m.group(2).replace(",", "."))


class Olcucu(QThread):
    yeni_olcum = Signal(object)

    def __init__(self):
        super().__init__()
        self._dur = threading.Event()
        self._duraklat = threading.Event()

    def duraklat(self, acik):
        if acik:
            self._duraklat.set()
        else:
            self._duraklat.clear()

    def durdur(self):
        self._dur.set()

    def run(self):
        gecit, son_arama, gw_yanit = None, -1e9, False
        with ThreadPoolExecutor(max_workers=4) as havuz:
            while not self._dur.is_set():
                if self._duraklat.is_set():
                    self._dur.wait(0.3)
                    continue
                basla = time.monotonic()
                if basla - son_arama > 60:
                    yeni = ag_gecidi()
                    son_arama = basla
                    if yeni != gecit:
                        gecit, gw_yanit = yeni, False

                isler = {ad: havuz.submit(tcp_ms, ip, port)
                         for ad, ip, port in HEDEFLER}
                gw_is = havuz.submit(ping_ms, gecit) if gecit else None
                wifi_is = havuz.submit(wifi.bilgi)
                sonuc = {ad: f.result() for ad, f in isler.items()}
                gw = gw_is.result() if gw_is else None
                wifi_var, ssid = wifi_is.result()
                if gw is not None:
                    gw_yanit = True

                basarili = [v for v in sonuc.values() if v is not None]
                self.yeni_olcum.emit({
                    "zaman": int(time.time()),
                    "ms": min(basarili) if basarili else None,
                    "gw": gw,
                    # Ağ geçidi ICMP'ye hiç yanıt vermediyse "bilinmiyor" say
                    "gw_var": bool(gecit) and gw_yanit,
                    "hedefler": sonuc,
                    "wifi_var": wifi_var,   # Wi-Fi adaptörü var mı
                    "ssid": ssid,           # bağlı Wi-Fi adı (bağlı değilse None)
                })
                self._dur.wait(max(0.2, ARALIK - (time.monotonic() - basla)))
