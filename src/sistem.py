"""Platform yardımcıları (Windows/Linux): veri klasörü, otomatik başlatma, tek kopya."""
import json
import os
import sys

from PySide6.QtNetwork import QLocalServer, QLocalSocket

try:
    import winreg
except ImportError:  # Windows dışı (geliştirme/test)
    winreg = None

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"

# Aynı kod tabanı iki giriş noktasıyla çalışır: normal Pinger ve Pinger for
# Manager. Veri klasörü, tek kopya soketi ve otomatik başlatma kaydı ayrıdır.
UYGULAMALAR = {
    "pinger": {"ad": "Pinger", "veri": "Pinger", "soket": "pinger-tek-kopya-6f2d",
               "otobaslat": "pinger.desktop", "portable": "pinger-veri"},
    "manager": {"ad": "Pinger for Manager", "veri": "PingerManager",
                "soket": "pinger-manager-tek-kopya-7a3e",
                "otobaslat": "pinger-manager.desktop",
                "portable": "pinger-manager-veri"},
}
_AKTIF = "pinger"


def uygulama_ayarla(kod):
    """Bu sürecin hangi sürüm olduğunu belirler ('pinger' veya 'manager')."""
    global _AKTIF
    if kod in UYGULAMALAR:
        _AKTIF = kod


def uygulama_bilgi():
    return UYGULAMALAR[_AKTIF]


def uygulama_kodu():
    return _AKTIF


def _otobaslat_yolu():
    return os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
        "autostart", uygulama_bilgi()["otobaslat"])


WINDOWS = sys.platform == "win32"


def uygulama_klasoru():
    """Çalıştırılan exe'nin (veya betiğin) bulunduğu klasör."""
    if _derlenmis_mi():
        try:
            yol = __compiled__.original_argv0  # noqa: F821
        except Exception:
            yol = None
        return os.path.dirname(os.path.abspath(yol or sys.argv[0]))
    return os.path.dirname(os.path.abspath(sys.argv[0]))


def portable_mi():
    """Yanında portable.txt varsa ya da --portable verildiyse taşınabilir mod."""
    return "--portable" in sys.argv or os.path.exists(
        os.path.join(uygulama_klasoru(), "portable.txt"))


def veri_klasoru():
    if portable_mi():
        yol = os.path.join(uygulama_klasoru(), uygulama_bilgi()["portable"])
        os.makedirs(yol, exist_ok=True)
        return yol
    if WINDOWS:
        taban = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    else:
        taban = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    yol = os.path.join(taban, uygulama_bilgi()["veri"])
    os.makedirs(yol, exist_ok=True)
    return yol


def exe_yolu():
    """Çalışan uygulamanın (derlenmişse exe/ikili dosya) tam yolu."""
    if _derlenmis_mi():
        try:
            yol = __compiled__.original_argv0  # noqa: F821
        except Exception:
            yol = None
        return os.path.abspath(yol or sys.argv[0])
    return os.path.abspath(sys.argv[0])


def derlenmis_mi():
    return _derlenmis_mi()


# ------------------------------------------------------------ ayarlar (JSON)
def _ayar_yolu():
    return os.path.join(veri_klasoru(), "ayarlar.json")


def ayar_oku():
    try:
        with open(_ayar_yolu(), encoding="utf-8") as f:
            veri = json.load(f)
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def ayar_yaz(**degerler):
    veri = ayar_oku()
    veri.update(degerler)
    try:
        with open(_ayar_yolu(), "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def _derlenmis_mi():
    try:
        __compiled__  # noqa: F821  (Nuitka tarafından tanımlanır)
        return True
    except NameError:
        return False


def _baslangic_komutu():
    if _derlenmis_mi():
        try:
            yol = __compiled__.original_argv0  # noqa: F821
        except Exception:
            yol = None
        yol = os.path.abspath(yol or sys.argv[0])
        return f'"{yol}" --tray'
    betik = os.path.abspath(sys.argv[0])
    py = sys.executable.replace("python.exe", "pythonw.exe") if WINDOWS else sys.executable
    return f'"{py}" "{betik}" --tray'


def baslangicta_mi():
    if not WINDOWS:
        return os.path.exists(_otobaslat_yolu())
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as k:
            winreg.QueryValueEx(k, uygulama_bilgi()["ad"])
            return True
    except OSError:
        return False


def baslangic_ayarla(acik):
    if not WINDOWS:
        yol = _otobaslat_yolu()
        if acik:
            os.makedirs(os.path.dirname(yol), exist_ok=True)
            with open(yol, "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\n"
                        f"Name={uygulama_bilgi()['ad']}\n"
                        f"Exec={_baslangic_komutu()}\nTerminal=false\n"
                        "X-GNOME-Autostart-enabled=true\n")
        elif os.path.exists(yol):
            os.remove(yol)
        return
    if winreg is None:
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN, 0, winreg.KEY_SET_VALUE) as k:
        if acik:
            winreg.SetValueEx(k, uygulama_bilgi()["ad"], 0, winreg.REG_SZ,
                              _baslangic_komutu())
        else:
            try:
                winreg.DeleteValue(k, uygulama_bilgi()["ad"])
            except OSError:
                pass


# ------------------------------------------------------------ tek kopya
def onceki_kopyayi_uyar():
    """Çalışan bir Pinger varsa ona 'pencereyi aç' der ve True döner."""
    s = QLocalSocket()
    s.connectToServer(uygulama_bilgi()["soket"])
    if s.waitForConnected(400):
        s.write(b"ac")
        s.flush()
        s.waitForBytesWritten(400)
        s.disconnectFromServer()
        return True
    return False


def sunucu_baslat(geri_cagri):
    ad = uygulama_bilgi()["soket"]
    QLocalServer.removeServer(ad)
    sunucu = QLocalServer()

    def yeni():
        while sunucu.hasPendingConnections():
            s = sunucu.nextPendingConnection()
            s.readyRead.connect(lambda s=s: (s.readAll(), geri_cagri()))
            s.disconnected.connect(s.deleteLater)

    sunucu.newConnection.connect(yeni)
    sunucu.listen(ad)
    return sunucu
