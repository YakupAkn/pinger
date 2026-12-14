"""Pinger for Manager - yerel ağdaki cihazları bulur.

Yöntem: önce /24 (gerekirse daha geniş) aralıktaki adreslere paralel ping
atılır, ardından işletim sisteminin ARP/komşu tablosu okunur. Ping'e yanıt
vermeyen telefonlar bile ARP tablosunda görülebildiği için cihaz tespiti
ping sonucundan daha güvenilirdir.

Bir cihaz tek ölçümde görünmediğinde hemen "çevrimdışı" sayılmaz; 3 ardışık
tarama boyunca görünmezse çevrimdışı olur. Böylece listede sürekli açılıp
kapanan hayalet cihazlar oluşmaz.
"""
import ipaddress
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import olcum
import sistem

_PENCERE_YOK = 0x08000000 if sys.platform == "win32" else 0
_GECERLI_MAC = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){5}$")

# Sık görülen üreticiler (OUI). Tam liste değildir; bilinmeyenler boş kalır.
OUI = {
    "001B63": "Apple", "3C0754": "Apple", "A4C361": "Apple", "F0DBE2": "Apple",
    "8C8590": "Apple", "DC2B2A": "Apple", "001451": "Apple", "00A040": "Apple",
    "001632": "Samsung", "002454": "Samsung", "34145F": "Samsung",
    "5CE8EB": "Samsung", "8C7712": "Samsung",
    "64B473": "Xiaomi", "7811DC": "Xiaomi", "9C99A0": "Xiaomi",
    "F8A45F": "Xiaomi", "50EC50": "Xiaomi",
    "00259E": "Huawei", "00E0FC": "Huawei", "286ED4": "Huawei",
    "48DB50": "Huawei", "5C7D5E": "Huawei",
    "001D0F": "TP-Link", "50C7BF": "TP-Link", "A42BB0": "TP-Link",
    "C46E1F": "TP-Link", "EC086B": "TP-Link",
    "001B21": "Intel", "3C970E": "Intel", "8086F2": "Intel", "A4C494": "Intel",
    "00E04C": "Realtek", "001731": "Asus", "2C56DC": "Asus", "1C872C": "Asus",
    "00000C": "Cisco", "001A2F": "Cisco", "0026CB": "Cisco",
    "240AC4": "Espressif", "3C71BF": "Espressif", "84F3EB": "Espressif",
    "A4CF12": "Espressif",
    "3C5AB4": "Google", "F4F5D8": "Google", "546009": "Google",
    "44650D": "Amazon", "74C246": "Amazon", "F0272D": "Amazon",
    "0013A9": "Sony", "0024BE": "Sony", "30F9ED": "Sony",
    "001C62": "LG", "0026E2": "LG", "58A2B5": "LG",
    "0017FA": "Microsoft", "0050F2": "Microsoft", "281878": "Microsoft",
    "B827EB": "Raspberry Pi", "DCA632": "Raspberry Pi", "E45F01": "Raspberry Pi",
    "000C29": "VMware", "005056": "VMware", "080027": "VirtualBox",
    "000D88": "D-Link", "0015E9": "D-Link", "1CBDB9": "D-Link",
    "000FB5": "Netgear", "20E52A": "Netgear", "A040A0": "Netgear",
    "000C42": "MikroTik", "4C5E0C": "MikroTik", "6C3B6B": "MikroTik",
    "DC2C6E": "MikroTik",
    "002722": "Ubiquiti", "0418D6": "Ubiquiti", "24A43C": "Ubiquiti",
    "788A20": "Ubiquiti",
    "0015EB": "ZTE", "344B50": "ZTE", "9C2EA1": "ZTE",
    "C83A35": "Tenda", "080BD0": "Tenda",
}


def _calistir(komut, zaman_asimi=6):
    try:
        return subprocess.run(
            komut, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL, text=True, errors="ignore",
            timeout=zaman_asimi, creationflags=_PENCERE_YOK).stdout
    except Exception:
        return ""


# ------------------------------------------------------------ ağ aralığı
def _psutil():
    try:
        import psutil
        return psutil
    except ImportError:
        return None


def yerel_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def yerel_ag():
    """(yerel_ip, ağ, taranacak_ip_listesi). Bulunamazsa (None, None, [])."""
    ip = yerel_ip()
    if not ip:
        return None, None, []
    maske = None
    psutil = _psutil()
    if psutil is not None:
        try:
            for ad, adresler in psutil.net_if_addrs().items():
                for a in adresler:
                    if a.family == socket.AF_INET and a.address == ip:
                        maske = a.netmask
                        break
                if maske:
                    break
        except Exception:
            maske = None
    try:
        ag = ipaddress.ip_network(f"{ip}/{maske or '255.255.255.0'}", strict=False)
    except ValueError:
        ag = ipaddress.ip_network(f"{ip}/24", strict=False)
    # Çok geniş ağlarda taramayı yerel /24 ile sınırla (hız ve nezaket).
    if ag.num_addresses > 512:
        ag = ipaddress.ip_network(f"{ip}/24", strict=False)
    ipler = [str(h) for h in ag.hosts()]
    return ip, ag, ipler


def ag_gecidi():
    return olcum.ag_gecidi()


# ------------------------------------------------------------ ARP / komşu
def _mac_bicim(ham):
    temiz = re.sub(r"[^0-9A-Fa-f]", "", ham).upper()
    if len(temiz) != 12:
        return None
    mac = ":".join(temiz[i:i + 2] for i in range(0, 12, 2))
    if mac in ("FF:FF:FF:FF:FF:FF", "00:00:00:00:00:00"):
        return None
    return mac


def arp_tablosu():
    """{ip: MAC}. Windows 'arp -a', Linux 'ip neigh' / 'arp -an'."""
    sonuc = {}
    if sistem.WINDOWS:
        cikti = _calistir(["arp", "-a"], 6)
        for satir in cikti.splitlines():
            m = re.match(r"^\s*(\d{1,3}(?:\.\d{1,3}){3})\s+"
                         r"([0-9a-fA-F]{2}(?:[-:][0-9a-fA-F]{2}){5})\s+\S+", satir)
            if m:
                mac = _mac_bicim(m.group(2))
                if mac:
                    sonuc[m.group(1)] = mac
    else:
        cikti = _calistir(["ip", "neigh", "show"], 6)
        for satir in cikti.splitlines():
            m = re.match(r"^(\d{1,3}(?:\.\d{1,3}){3})\s.*?\blladdr\s+"
                         r"([0-9a-fA-F:]{17})", satir)
            if m:
                mac = _mac_bicim(m.group(2))
                if mac:
                    sonuc[m.group(1)] = mac
        if not sonuc and shutil.which("arp"):
            cikti = _calistir(["arp", "-an"], 6)
            for satir in cikti.splitlines():
                m = re.search(r"\((\d{1,3}(?:\.\d{1,3}){3})\)\s+at\s+"
                              r"([0-9a-fA-F:]{17})", satir)
                if m:
                    mac = _mac_bicim(m.group(2))
                    if mac:
                        sonuc[m.group(1)] = mac
    return sonuc


def benim_macler():
    macler = set()
    psutil = _psutil()
    if psutil is None:
        return macler
    try:
        for adresler in psutil.net_if_addrs().values():
            for a in adresler:
                if a.family == psutil.AF_LINK and a.address:
                    mac = _mac_bicim(a.address)
                    if mac:
                        macler.add(mac)
    except Exception:
        pass
    return macler


def uretici(mac):
    """OUI'den üretici tahmini. Rastgele MAC ise bunu belirtir."""
    if not mac:
        return "Bilinmiyor"
    ilk = int(mac[:2], 16)
    if ilk & 0x02:
        return "Rastgele MAC (özel Wi-Fi adresi)"
    return OUI.get(mac.replace(":", "")[:6], "Bilinmiyor")


# ------------------------------------------------------------ isim çözümleme
def netbios_adi(ip):
    if not sistem.WINDOWS:
        return None
    cikti = _calistir(["nbtstat", "-A", ip], 3)
    for satir in cikti.splitlines():
        m = re.match(r"^\s*(\S{1,15})\s+<00>\s+UNIQUE", satir, re.I)
        if m:
            return m.group(1).strip()
    return None


def _dns_adi(ip):
    eski = socket.getdefaulttimeout()
    try:
        socket.setdefaulttimeout(0.9)
        ad = socket.gethostbyaddr(ip)[0]
        ad = ad.strip().split(".")[0]
        if not ad or re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", ad) or ad == ip:
            return None
        return ad
    except Exception:
        return None
    finally:
        socket.setdefaulttimeout(eski)


def cihaz_adi(ip):
    ad = _dns_adi(ip)
    if ad:
        return ad
    return netbios_adi(ip)


def ping_toplu(ipler, zaman_asimi_ms=500, isci=48):
    """Adreslere paralel ping atar (ARP tablosunu doldurmak için)."""
    if not ipler:
        return
    with ThreadPoolExecutor(max_workers=isci) as havuz:
        list(havuz.map(lambda ip: olcum.ping_ms(ip, zaman_asimi_ms), ipler))


# ------------------------------------------------------------ depo
class CihazDepo:
    def __init__(self, yol):
        self.yol = yol
        self.db = sqlite3.connect(yol)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS cihaz (
                mac TEXT PRIMARY KEY, ip TEXT, ad TEXT, host TEXT, vendor TEXT,
                ilk INTEGER, son INTEGER, kacirma INTEGER DEFAULT 0,
                cevrimici INTEGER DEFAULT 0, benim INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS ix_cihaz_son ON cihaz(son);
        """)
        self.db.commit()

    def hepsi(self):
        satirlar = self.db.execute(
            "SELECT mac, ip, ad, host, vendor, ilk, son, kacirma, cevrimici, benim "
            "FROM cihaz").fetchall()
        sonuc = [{"mac": m, "ip": i, "ad": a, "host": h, "vendor": v,
                  "ilk": ilk, "son": s, "kacirma": k, "cevrimici": bool(c),
                  "benim": bool(b)}
                 for m, i, a, h, v, ilk, s, k, c, b in satirlar]
        sonuc.sort(key=lambda c: (not c["cevrimici"], not c["benim"],
                                  (c["ad"] or c["host"] or c["vendor"] or "").lower()))
        return sonuc

    def isim_ata(self, mac, ad):
        self.db.execute("UPDATE cihaz SET ad=? WHERE mac=?", ((ad or "").strip() or None, mac))
        self.db.commit()

    def gorulen(self, mac, ip, vendor, host, benim, ts):
        satir = self.db.execute(
            "SELECT ilk, host, ad, vendor FROM cihaz WHERE mac=?", (mac,)).fetchone()
        if satir:
            self.db.execute(
                "UPDATE cihaz SET ip=?, son=?, kacirma=0, cevrimici=1, benim=?, "
                "host=COALESCE(?, host), vendor=COALESCE(?, vendor) WHERE mac=?",
                (ip, ts, int(benim), host, vendor, mac))
        else:
            self.db.execute(
                "INSERT INTO cihaz (mac, ip, ad, host, vendor, ilk, son, kacirma, "
                "cevrimici, benim) VALUES (?,?,NULL,?,?,?,?,0,1,?)",
                (mac, ip, host, vendor, ts, ts, int(benim)))
        self.db.commit()

    def gorulmeyenler(self, gorulen, ts):
        for mac, kacirma, cevrimici in self.db.execute(
                "SELECT mac, kacirma, cevrimici FROM cihaz").fetchall():
            if mac in gorulen:
                continue
            k = (kacirma or 0) + 1
            self.db.execute(
                "UPDATE cihaz SET kacirma=?, cevrimici=? WHERE mac=?",
                (k, 0 if k >= 3 else int(cevrimici), mac))
        self.db.commit()

    def eksik_hostlar(self, limit=24):
        return [r[0] for r in self.db.execute(
            "SELECT mac FROM cihaz WHERE host IS NULL OR host='' LIMIT ?", (limit,))]

    def host_yaz(self, mac, host):
        if host:
            self.db.execute("UPDATE cihaz SET host=? WHERE mac=?", (host, mac))
            self.db.commit()

    def temizle(self, gun=30, simdi=None):
        sinir = (simdi or int(time.time())) - gun * 86400
        self.db.execute("DELETE FROM cihaz WHERE benim=0 AND son < ?", (sinir,))
        self.db.commit()

    def kapat(self):
        try:
            self.db.commit()
            self.db.close()
        except sqlite3.Error:
            pass


# ------------------------------------------------------------ tarama işi
class Tarayici:
    """Tek bir taramayı çalıştırır (QThread içinden çağrılır)."""

    def __init__(self, depo):
        self.depo = depo

    def tara(self):
        ip, ag, ipler = yerel_ag()
        if not ip:
            return {"hata": "Yerel ağ adresi bulunamadı.",
                    "cihazlar": self.depo.hepsi(), "ag": None, "ip": None}
        ping_toplu(ipler)
        time.sleep(0.25)  # ARP tablosunun dolması için kısa bekleme
        arp = arp_tablosu()
        izinli = set(ipler)
        gecit = ag_gecidi()
        if gecit:
            izinli.add(gecit)
        benim = benim_macler()
        simdi = int(time.time())
        gorulen = set()
        isimsiz = []

        for adres, mac in arp.items():
            if adres not in izinli and adres != gecit:
                continue
            if mac in benim and adres != (ip):
                # Aynı makinenin başka arayüzü olabilir; yine de göster.
                pass
            self.depo.gorulen(mac, adres, uretici(mac), None,
                              mac in benim, simdi)
            gorulen.add(mac)
            if mac not in benim:
                isimsiz.append((mac, adres))

        # Yeni cihazların adını paralel çöz (DNS/NetBIOS yavaş olabilir).
        eksik = set(self.depo.eksik_hostlar())
        adaylar = [(m, a) for m, a in isimsiz if m in eksik]
        if adaylar:
            with ThreadPoolExecutor(max_workers=8) as havuz:
                for (mac, adres), ad in zip(
                        adaylar, havuz.map(lambda x: cihaz_adi(x[1]), adaylar)):
                    self.depo.host_yaz(mac, ad)

        self.depo.gorulmeyenler(gorulen, simdi)
        return {"hata": None, "cihazlar": self.depo.hepsi(),
                "ag": str(ag) if ag else None, "ip": ip,
                "cevrimici": sum(1 for c in self.depo.hepsi() if c["cevrimici"])}
