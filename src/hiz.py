"""İndirme hızı ölçümü ve veri tasarrufu yardımcıları.

Hız testi Cloudflare'in herkese açık indirme uç noktasını kullanır:
https://speed.cloudflare.com/__down?bytes=...

Ölçüm süre ve boyut sınırlıdır: süre dolunca ya da istenen boyuta ulaşınca
bağlantı kapatılır. Test sırasında kullanıcı trafiği varsa test atlanır
(sonucu bozmamak ve kotayı korumak için). Veri tasarrufu modunda hız testi
hiç çalışmaz; bunun yerine ağ sayaçlarından pasif kullanım hızı okunur.
"""
import threading
import time
import urllib.request

from PySide6.QtCore import QThread, Signal

import sistem
import surum

CF_URL = "https://speed.cloudflare.com/__down?bytes={bayt}"
VARSAYILAN = {
    "hiz_testi": True,               # indirme hızı ölçümü açık mı
    "hiz_aralik_dk": 15,             # iki test arası dakika (10/15/30)
    "hiz_boyut_mb": 5,               # test başına en fazla veri (2/5/10 MB)
    "hiz_sure_sn": 6,                # bir testin en uzun süresi
    "veri_tasarrufu": False,         # kullanıcı tasarruf modunu elle açtı mı
    "veri_tasarrufu_otomatik": True, # ölçülü bağlantıda otomatik tasarruf
}

_TRAFIK_ESIK = 400_000   # B/s; bundan hızlı kullanıcı trafiği varsa test atlanır


def ayarlar():
    """Kayıtlı ayarları varsayılanlarla birleştirir."""
    a = dict(VARSAYILAN)
    a.update({k: v for k, v in sistem.ayar_oku().items() if k in VARSAYILAN})
    return a


def kaydet(**degerler):
    sistem.ayar_yaz(**degerler)


# ------------------------------------------------------------ pasif sayaç
_son_sayac = None


def _psutil():
    try:
        import psutil
        return psutil
    except ImportError:
        return None


def pasif_hiz():
    """Son çağrıdan bu yana indirilen bayt/sn. İlk çağrıda None döner."""
    global _son_sayac
    psutil = _psutil()
    if psutil is None:
        return None
    try:
        sayac = psutil.net_io_counters()
    except Exception:
        return None
    simdi = time.monotonic()
    if _son_sayac is None:
        _son_sayac = (simdi, sayac.bytes_recv, sayac.bytes_sent)
        return None
    gecen = simdi - _son_sayac[0]
    if gecen < 0.5:
        return None
    hiz = max(0.0, (sayac.bytes_recv - _son_sayac[1]) / gecen)
    _son_sayac = (simdi, sayac.bytes_recv, sayac.bytes_sent)
    return hiz


def trafik_hizi(aralik=0.8):
    """Kısa bir örnekle anlık toplam indirme trafiği (B/s). Bilinemezse None."""
    psutil = _psutil()
    if psutil is None:
        return None
    try:
        a = psutil.net_io_counters()
        time.sleep(aralik)
        b = psutil.net_io_counters()
    except Exception:
        return None
    return max(0.0, (b.bytes_recv - a.bytes_recv) / max(0.01, aralik))


# ------------------------------------------------------------ ölçülü bağlantı
_olculu_onbellek = (0.0, False)


def olculu_baglanti():
    """Windows'ta bağlantı 'ölçülü' (metered) olarak işaretliyse True.

    Linux'ta NetworkManager varsa 'metered' durumuna bakılır. Belirlenemezse
    False döner (otomatik tasarruf devreye girmez). Sonuç 60 sn önbelleklenir.
    """
    global _olculu_onbellek
    simdi = time.monotonic()
    if simdi - _olculu_onbellek[0] < 60:
        return _olculu_onbellek[1]
    sonuc = False
    if sistem.WINDOWS:
        try:
            import winreg
            yol = (r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
                   r"\NetworkList\DefaultMediaCost")
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, yol) as k:
                for ad in ("WiFi", "Wi-Fi", "WiMax"):
                    try:
                        if int(winreg.QueryValueEx(k, ad)[0]) == 2:
                            sonuc = True
                            break
                    except OSError:
                        continue
        except Exception:
            pass
    else:
        try:
            import shutil
            import subprocess
            if shutil.which("nmcli"):
                cikti = subprocess.run(
                    ["nmcli", "-t", "-f", "GENERAL.METERED", "dev", "show"],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                    errors="ignore", timeout=4).stdout
                sonuc = "yes" in cikti.lower()
        except Exception:
            pass
    _olculu_onbellek = (simdi, sonuc)
    return sonuc


def etkin_tasarruf(a=None):
    """Elle açılan ya da ölçülü bağlantı nedeniyle etkin tasarruf modu."""
    a = a or ayarlar()
    if a.get("veri_tasarrufu"):
        return True
    return bool(a.get("veri_tasarrufu_otomatik", True) and olculu_baglanti())


# ------------------------------------------------------------ hız testi
def mbps(bayt, saniye):
    return (bayt * 8.0 / 1_000_000.0) / max(0.001, saniye)


def olc(boyut_mb=5, sure_sn=6, iptal=None, ilerleme=None):
    """Süre/boyut sınırlı indirme testi. Sonucu sözlük olarak döner."""
    import olcum

    boyut_mb = max(1, int(boyut_mb))
    sure_sn = max(2, float(sure_sn))
    bayt_hedef = int(boyut_mb * 1024 * 1024)
    url = CF_URL.format(bayt=bayt_hedef)
    istek = urllib.request.Request(
        url, headers={"User-Agent": f"Pinger/{surum.SURUM}"})
    bas = time.perf_counter()
    okunan = 0
    hata = None
    ping = {}

    def ping_isi():
        degerler = []
        while time.perf_counter() - bas < sure_sn:
            if iptal is not None and iptal.is_set():
                break
            ms = olcum.tcp_ms("1.1.1.1", 443, 1.2)
            if ms is not None:
                degerler.append(ms)
            time.sleep(0.8)
        ping["max"] = max(degerler) if degerler else None

    ping_t = threading.Thread(target=ping_isi, daemon=True)
    ping_t.start()
    try:
        with urllib.request.urlopen(istek, timeout=8) as y:
            while True:
                if iptal is not None and iptal.is_set():
                    break
                parca = y.read(65536)
                if not parca:
                    break
                okunan += len(parca)
                if ilerleme is not None:
                    ilerleme(okunan, bayt_hedef)
                if time.perf_counter() - bas >= sure_sn:
                    break
                if okunan >= bayt_hedef:
                    break
    except Exception as e:  # ağ hatası, zaman aşımı, iptal
        if not (iptal is not None and iptal.is_set()):
            hata = str(e)[:200]
    sure = max(0.05, time.perf_counter() - bas)
    ping_t.join(2.5)
    return {
        "ts": int(time.time()),
        "mbps": None if not okunan else round(mbps(okunan, sure), 2),
        "mb": round(okunan / (1024 * 1024), 2),
        "sure": round(sure, 2),
        "boyut_mb": boyut_mb,
        "ping_ms": ping.get("max"),
        "hata": hata,
    }


class HizTesti(QThread):
    """Arka planda tek bir hız testi çalıştırır."""
    bitti = Signal(object)

    def __init__(self, boyut_mb=5, sure_sn=6, trafik_kontrol=True):
        super().__init__()
        self.boyut_mb = boyut_mb
        self.sure_sn = sure_sn
        self.trafik_kontrol = trafik_kontrol
        self._iptal = threading.Event()

    def iptal(self):
        self._iptal.set()

    def run(self):
        if self._iptal.is_set():
            return
        if self.trafik_kontrol:
            trafik = trafik_hizi(0.8)
            if trafik is not None and trafik > _TRAFIK_ESIK:
                self.bitti.emit({"atlandi": True, "trafik": trafik,
                                 "ts": int(time.time())})
                return
        self.bitti.emit(olc(self.boyut_mb, self.sure_sn, self._iptal))


def hiz_metni(bayt_sn):
    """Pasif sayaç için okunabilir hız: (değer, birim)."""
    if bayt_sn is None:
        return "—", ""
    if bayt_sn >= 1024 * 1024:
        return f"{bayt_sn / (1024 * 1024):.2f}", "MB/s"
    return f"{bayt_sn / 1024:.0f}", "KB/s"
