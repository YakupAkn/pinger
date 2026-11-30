"""Wi-Fi bilgisi: bağlı ağın adı (SSID) ve Wi-Fi adaptörünün var olup olmadığı.

Windows: netsh wlan show interfaces
Linux  : iwgetid / nmcli / iw (hangisi kuruluysa)
"""
import glob
import re
import shutil
import subprocess
import sys

_PENCERE_YOK = 0x08000000 if sys.platform == "win32" else 0

KABLOLU = "Kablolu (Wi-Fi dışı)"   # Wi-Fi yok ama internet çalışıyor (ethernet vb.)


def _calistir(komut, zaman_asimi=4):
    try:
        return subprocess.run(
            komut, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL, text=True, errors="ignore",
            timeout=zaman_asimi, creationflags=_PENCERE_YOK,
        ).stdout
    except Exception:
        return ""


# ------------------------------------------------------------ Windows
def netsh_coz(cikti):
    """netsh çıktısından (var, ssid). Dil bağımsız: 'SSID' ve 'GUID' anahtarları çevrilmez."""
    var = bool(re.search(r"^\s*GUID\s*:", cikti, re.M | re.I))
    ssid = None
    # 'BSSID' satırı ayrı; yalnızca satır başındaki 'SSID' (ve 'SSID 1' gibi) alınır
    m = re.search(r"^\s*SSID(?:\s+\d+)?\s*:\s*(.*?)\s*$", cikti, re.M)
    if m and m.group(1):
        ssid = m.group(1)
        var = True
    return var, ssid


def _windows():
    return netsh_coz(_calistir(["netsh", "wlan", "show", "interfaces"]))


# ------------------------------------------------------------ Linux
def _linux_adaptor_var():
    return bool(glob.glob("/sys/class/net/*/wireless")
                or glob.glob("/sys/class/net/*/phy80211"))


def nmcli_coz(cikti):
    """'yes:AğAdı' satırlarından bağlı olanın adı. Ad içindeki ':' '\\:' ile kaçırılır."""
    for satir in cikti.splitlines():
        if satir.startswith("yes:") or satir.startswith("evet:"):
            ad = satir.split(":", 1)[1].replace("\\:", ":").strip()
            return ad or None
    return None


def iw_coz(cikti):
    m = re.search(r"^\s*SSID:\s*(.+?)\s*$", cikti, re.M)
    return m.group(1) if m else None


def _linux():
    var = _linux_adaptor_var()
    if shutil.which("iwgetid"):
        ad = _calistir(["iwgetid", "-r"]).strip()
        if ad:
            return True, ad
    if shutil.which("nmcli"):
        ad = nmcli_coz(_calistir(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"]))
        if ad:
            return True, ad
        if not var:  # nmcli Wi-Fi aygıtı biliyor mu?
            var = "wifi" in _calistir(["nmcli", "-t", "-f", "TYPE", "dev"])
    if shutil.which("iw"):
        for yol in glob.glob("/sys/class/net/*/wireless"):
            arayuz = yol.split("/")[4]
            ad = iw_coz(_calistir(["iw", "dev", arayuz, "link"]))
            if ad:
                return True, ad
    return var, None


def bilgi():
    """(adaptor_var, ssid). ssid bağlı değilse None."""
    try:
        return _windows() if sys.platform == "win32" else _linux()
    except Exception:
        return False, None
