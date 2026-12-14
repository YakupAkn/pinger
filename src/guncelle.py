"""GitHub release kontrolü, indirme ve güncelleme uygulama (arayüzsüz mantık)."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from urllib.parse import urlparse

import sistem
import surum

IZINLI_SUNUCULAR = ("github.com", "objects.githubusercontent.com",
                    "release-assets.githubusercontent.com")
ERTELE_SN = 24 * 3600        # "Daha sonra hatırlat" -> 24 saat sonra tekrar sor
KONTROL_ARALIK_SN = 6 * 3600
VARLIK = {                   # uygulama ve kurulum türüne göre indirilecek dosya
    "pinger": {
        "setup": "pinger-setup.exe",
        "windows-portable": "pinger-portable-windows.zip",
        "linux": "pinger-portable-linux.tar.gz",
    },
    "manager": {
        "setup": "pinger-setup.exe",
        "windows-portable": "pinger-manager-windows.zip",
        "linux": "pinger-manager-linux.tar.gz",
    },
}
_UA = f"Pinger/{surum.SURUM}"


def _varlik_adi(tur):
    return VARLIK.get(sistem.uygulama_kodu(), VARLIK["pinger"]).get(tur)


def _exe_adi():
    return "pinger-manager.exe" if sistem.uygulama_kodu() == "manager" else "pinger.exe"


def surum_tuple(metin):
    """'v1.2.3' -> (1, 2, 3). Çözülemezse None."""
    sayilar = re.findall(r"\d+", (metin or "").split("-")[0])
    if not sayilar:
        return None
    t = [int(x) for x in sayilar[:3]]
    return tuple(t + [0] * (3 - len(t)))


def yeni_mi(tag, mevcut=None):
    a, b = surum_tuple(tag), surum_tuple(mevcut or surum.SURUM)
    return bool(a and b and a > b)


def kurulum_turu():
    """'setup' | 'windows-portable' | 'linux' | 'yok' (kaynaktan çalışıyorsa: otomatik güncelleme yok)."""
    if not sistem.derlenmis_mi():
        return "yok"
    if sys.platform == "win32":
        return "windows-portable" if sistem.portable_mi() else "setup"
    return "linux"


def _guvenli(url):
    return urlparse(url).scheme == "https" and urlparse(url).hostname in IZINLI_SUNUCULAR


def _istek(url, kabul="application/vnd.github+json"):
    return urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": kabul})


def kontrol_et(url=None, mevcut=None):
    """Yeni sürüm varsa bilgi sözlüğü, yoksa None. Ağ hatasında istisna fırlatır."""
    with urllib.request.urlopen(_istek(url or surum.API_URL), timeout=12) as r:
        d = json.load(r)
    tag = d.get("tag_name") or ""
    if d.get("draft") or d.get("prerelease") or not yeni_mi(tag, mevcut):
        return None
    tur = kurulum_turu()
    varlik = None
    varlik_adi = _varlik_adi(tur)
    for a in d.get("assets") or []:
        if a.get("name") == varlik_adi:
            varlik = {"ad": a["name"], "url": a.get("browser_download_url", ""),
                      "boyut": a.get("size") or 0,
                      "sha256": (a.get("digest") or "").removeprefix("sha256:") or None}
    return {"tag": tag, "surum": tag.lstrip("vV"), "baslik": d.get("name") or tag,
            "notlar": (d.get("body") or "").strip(), "sayfa": d.get("html_url") or surum.SAYFA_URL,
            "tur": tur, "varlik": varlik}


def indir(varlik, ilerleme=lambda yuzde: None, klasor=None):
    """Varlığı geçici klasöre indirir, SHA-256 doğrular, dosya yolunu döndürür."""
    if not _guvenli(varlik["url"]):
        raise ValueError("Güvenilmeyen indirme adresi")
    klasor = klasor or tempfile.mkdtemp(prefix="pinger-guncelleme-")
    os.makedirs(klasor, exist_ok=True)
    yol = os.path.join(klasor, os.path.basename(varlik["ad"]))
    h = hashlib.sha256()
    with urllib.request.urlopen(_istek(varlik["url"], "application/octet-stream"),
                                timeout=30) as r:
        if urlparse(r.geturl()).hostname not in IZINLI_SUNUCULAR:
            raise ValueError("Güvenilmeyen yönlendirme")
        toplam = int(r.headers.get("Content-Length") or varlik.get("boyut") or 0)
        okunan = 0
        with open(yol, "wb") as f:
            while True:
                parca = r.read(65536)
                if not parca:
                    break
                f.write(parca)
                h.update(parca)
                okunan += len(parca)
                if toplam:
                    ilerleme(min(100, int(okunan * 100 / toplam)))
    if varlik.get("sha256") and h.hexdigest().lower() != varlik["sha256"].lower():
        raise ValueError("İndirilen dosya doğrulanamadı (SHA-256 uyuşmuyor)")
    ilerleme(100)
    return yol


def _ayikla(arsiv, ad, hedef):
    """zip / tar.gz içinden 'ad' adlı dosyayı hedef yola çıkarır."""
    if arsiv.endswith(".zip"):
        with zipfile.ZipFile(arsiv) as z:
            for m in z.namelist():
                if m.rstrip("/").split("/")[-1] == ad and not m.endswith("/"):
                    with z.open(m) as src, open(hedef, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    return
    else:
        with tarfile.open(arsiv) as t:
            for m in t.getmembers():
                if m.isfile() and m.name.split("/")[-1] == ad:
                    with t.extractfile(m) as src, open(hedef, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    return
    raise FileNotFoundError(f"Arşivde {ad} bulunamadı")


def _programfiles_mi(yol):
    for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        p = os.environ.get(k)
        if p and os.path.normcase(yol).startswith(os.path.normcase(p)):
            return True
    return False


def uygula(yol, tur):
    """İndirilen güncellemeyi başlatır. True dönerse uygulama hemen kapanmalıdır."""
    exe = sistem.exe_yolu()
    ayri = {}
    if sys.platform == "win32":
        # CREATE_NO_WINDOW: yardımcı cmd/bat gizli konsolda çalışsın. DETACHED_PROCESS ile
        # birlikte kullanılamaz (yok sayılır) ve "tasklist | find" boru hattı görünür bir
        # konsol penceresi açardı. CREATE_NEW_PROCESS_GROUP ile Ctrl+C'den izole edilir.
        ayri["creationflags"] = 0x08000000 | 0x00000200   # CREATE_NO_WINDOW | NEW_PROCESS_GROUP
    else:
        ayri["start_new_session"] = True

    if tur == "setup":
        mod = "/ALLUSERS" if _programfiles_mi(exe) else "/CURRENTUSER"
        ad = os.path.basename(exe)
        # Kurulumu hemen başlatma: pinger.exe hâlâ çalışırken dosyası değiştirilemez ve sessiz
        # kurulum "geri alınıyor" diye sonuçlanır. Betik, uygulama tamamen kapanana kadar
        # (en çok ~30 dk) bekler, sonra kurulumu çalıştırır.
        bat = os.path.join(os.path.dirname(yol), "guncelle.bat")
        with open(bat, "w", encoding="utf-8") as f:
            f.write("@echo off\r\nset n=0\r\n:bekle\r\nset /a n+=1\r\n"
                    "if %n% gtr 1800 exit /b 1\r\n"
                    "ping 127.0.0.1 -n 2 >nul\r\n"
                    f'tasklist /FI "IMAGENAME eq {ad}" 2>nul | find /I "{ad}" >nul\r\n'
                    "if not errorlevel 1 goto bekle\r\n"
                    f'"{yol}" /SILENT /NOCANCEL /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS '
                    f"/GUNCELLEME=1 /SURUM={sistem.uygulama_kodu()} {mod}\r\n")
        subprocess.Popen(["cmd", "/c", bat], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True, **ayri)
        return True

    yeni = exe + ".yeni"
    if tur == "windows-portable":
        _ayikla(yol, _exe_adi(), yeni)
        # Taşınabilir mod başlatma bayrağıyla açılmışsa yeni süreç de aynı modda açılmalı;
        # yoksa veri klasörü aniden %LOCALAPPDATA%\Pinger'a döner (ayarlar "sıfırlanmış" görünür).
        bayrak = " --portable" if sistem.portable_mi() else ""
        bat = os.path.join(os.path.dirname(yol), "guncelle.bat")
        with open(bat, "w", encoding="utf-8") as f:
            f.write("@echo off\r\nset n=0\r\n:dene\r\nset /a n+=1\r\n"
                    "if %n% gtr 30 exit /b 1\r\n"
                    "ping 127.0.0.1 -n 2 >nul\r\n"
                    f'move /y "{yeni}" "{exe}" >nul 2>nul\r\n'
                    "if errorlevel 1 goto dene\r\n"
                    f'start "" "{exe}"{bayrak} --tray\r\n')
        subprocess.Popen(["cmd", "/c", bat], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True, **ayri)
        return True

    if tur == "linux":
        _ayikla(yol, "pinger-manager" if sistem.uygulama_kodu() == "manager"
                else "pinger", yeni)
        os.chmod(yeni, 0o755)
        os.replace(yeni, exe)       # çalışan dosyanın üzerine yazmak Linux'ta güvenlidir
        # Eski kopya kapanırken tek-kopya soketi boşalsın diye gecikmeli başlat
        subprocess.Popen(["sh", "-c", 'sleep 6; exec "$0" --tray', exe],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True, **ayri)
        return True
    return False
