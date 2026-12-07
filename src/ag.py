"""Ağ bazlı özet: 10 üzerinden puan ve her ağ için ayrı JSON dosyası.

Her ağ 7 puanla başlar; kesinti, paket kaybı, gecikme, dalgalanma (jitter) ve
Wi-Fi kopmaları puanı düşürür, iyi performans (düşük gecikme/jitter, kayıpsız
ve kesintisiz bağlantı) en çok +3 puan ekler. Sonuç 0-10 aralığındadır.
Puan son 24 saati (bu sürede sıfırlandıysa sıfırlamadan sonrasını)
değerlendirir. Tüm sayaçlar Depo'daki 'ag' tablosunda birikimli tutulur
(30 günlük ham ölçüm temizliğinden etkilenmez).
"""
import hashlib
import json
import os
import re
import time

NEDEN_ADI = {
    "wifi": "Wi-Fi bağlantısı koptu",
    "yerel": "Yerel ağ (modem/router)",
    "internet": "İnternet servis sağlayıcısı",
    "bilinmiyor": "Belirlenemedi",
}
GUVENILIR_SN = 600   # bu kadar izlenmemiş ağın puanı "ön değerlendirme" sayılır
TABAN_SN = 3600      # puanda oranlar en az 1 saatlik izlemeye göre hesaplanır:
                     # yeni bir ağdaki tek kısa kopma puanı hemen sıfırlamasın

TABAN_PUAN = 7.0

# (ad, en çok düşülecek puan) - toplam 10
AGIRLIK = {"kesinti": 4.0, "kayip": 2.0, "gecikme": 1.5, "jitter": 1.5, "wifi": 1.0}
# İyi performansın ekleyebileceği en çok puan (toplam 3)
KAZANC = {"gecikme": 1.0, "jitter": 0.8, "kayip": 0.7, "kesinti": 0.5}


def _sinirla(x, ust):
    return max(0.0, min(ust, x))


def ozet(a, simdi_acik_sn=0):
    """Sayaç sözlüğünden (Depo.ag_sayaclari) okunabilir özet + puan üretir.

    Puan son 24 saatin sayaçlarıyla hesaplanır; böylece düzelen bir bağlantının
    puanı eski kesintiler yüzünden takılı kalmaz.
    simdi_acik_sn: şu an süren kesintinin henüz sayaca eklenmemiş süresi.
    """
    p = a.get("pencere") or a
    izlenen = p["izlenen_sn"]
    kopuk = p["kopuk_sn"] + max(0, simdi_acik_sn)
    kopuk = min(kopuk, izlenen) if izlenen else kopuk
    ort = p["ms_topl"] / p["ms_n"] if p["ms_n"] else None
    jit = p["jit_topl"] / p["jit_n"] if p["jit_n"] else None
    gw = p["gw_topl"] / p["gw_n"] if p["gw_n"] else None
    kayip = p["hata"] / p["n"] * 100.0 if p["n"] else None
    kopuk_yuzde = kopuk / izlenen * 100.0 if izlenen else 0.0
    gun = izlenen / 86400.0

    kopuk_puan = kopuk / max(izlenen, TABAN_SN) * 100.0
    kayip_puan = p["hata"] / max(p["n"], TABAN_SN / 3.0) * 100.0
    ceza = {
        # %1 kopuk = 0,8 puan; %5 ve üstü = 4 puan
        "kesinti": _sinirla(kopuk_puan * 0.8, AGIRLIK["kesinti"]),
        # %5 paket kaybı = 2 puan
        "kayip": _sinirla(kayip_puan * 0.4, AGIRLIK["kayip"]),
        # 40 ms'ye kadar ceza yok, 200 ms'de tam ceza
        "gecikme": _sinirla(((ort or 0.0) - 40.0) / 160.0 * AGIRLIK["gecikme"], AGIRLIK["gecikme"]),
        # 5 ms'ye kadar ceza yok, 50 ms'de tam ceza
        "jitter": _sinirla(((jit or 0.0) - 5.0) / 45.0 * AGIRLIK["jitter"], AGIRLIK["jitter"]),
        # günde 4 Wi-Fi kopması = 1 puan (izlenen süre 1 günden kısaysa 1 gün sayılır)
        "wifi": _sinirla(p["wifi_kopma_n"] / max(gun, 1.0) * 0.25, AGIRLIK["wifi"]),
    }

    if not izlenen:             # veri yok: puan tam taban puanıdır
        ceza = dict.fromkeys(ceza, 0.0)

    # Puanı yükseltenler: yalnızca yeterince izlenmiş ağlarda, iyi değerler için.
    kazanc = dict.fromkeys(KAZANC, 0.0)
    if izlenen >= GUVENILIR_SN and p["n"]:
        if ort is not None:
            kazanc["gecikme"] = KAZANC["gecikme"] if ort <= 25 else 0.5 if ort <= 40 else 0.0
        if jit is not None:
            kazanc["jitter"] = KAZANC["jitter"] if jit <= 3 else 0.5 if jit <= 8 else 0.0
        if kayip is not None:
            kazanc["kayip"] = KAZANC["kayip"] if p["hata"] == 0 else 0.4 if kayip <= 0.5 else 0.0
        if kopuk <= 0:
            kazanc["kesinti"] = KAZANC["kesinti"]

    puan = round(max(0.0, min(10.0, TABAN_PUAN - sum(ceza.values()) + sum(kazanc.values()))), 1)
    return {
        "puan": puan,
        "puan_guvenilir": izlenen >= GUVENILIR_SN,
        "izlenen_saat": round(izlenen / 3600.0, 2),
        "kopuk_saat": round(kopuk / 3600.0, 2),
        "kopuk_yuzde": round(kopuk_yuzde, 2),
        "kesinti_sayisi": p["kesinti_n"],
        "wifi_kopma_sayisi": p["wifi_kopma_n"],
        "en_uzun_kesinti_sn": p["en_uzun_sn"],
        "ortalama_ping_ms": None if ort is None else round(ort, 1),
        "en_yuksek_ping_ms": None if p["ms_max"] is None else round(p["ms_max"], 1),
        "jitter_ms": None if jit is None else round(jit, 1),
        "ag_gecidi_ort_ms": None if gw is None else round(gw, 1),
        "paket_kaybi_yuzde": None if kayip is None else round(kayip, 2),
        "olcum_sayisi": p["n"],
        "ilk_gorulme": a["ilk"],
        "son_gorulme": a["son"],
        "puan_kirilimi": {k: round(-v, 2) for k, v in ceza.items()},
        "puan_kazanci": {k: round(v, 2) for k, v in kazanc.items()},
        "puan_kazanci_toplam": round(sum(kazanc.values()), 2),
    }


def puan_rengi_kodu(p):
    """'iyi' / 'uyari' / 'kotu' - arayüz renklendirmesi için."""
    return "iyi" if p >= 8 else "uyari" if p >= 5 else "kotu"


# ------------------------------------------------------------ dosyalar
def dosya_adi(ssid):
    temiz = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", ssid).strip(". ") or "adsiz"
    temiz = temiz[:80]
    if temiz != ssid:  # temizlenen adlar çakışmasın
        temiz += "-" + hashlib.sha1(ssid.encode("utf-8")).hexdigest()[:6]
    return temiz + ".json"


def _zaman(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)) if ts else None


def yaz(klasor, depo, simdi=None):
    """Her ağ için <klasor>/<ağ>.json dosyasını günceller. Yazılan ağ sayısını döner."""
    os.makedirs(klasor, exist_ok=True)
    simdi = simdi or int(time.time())
    acik = depo.acik_kesinti_bilgisi()  # (ssid, süre) veya None
    sayi = 0
    for ssid, a in depo.ag_sayaclari().items():
        acik_sn = acik[1] if acik and acik[0] == ssid else 0
        veri = ozet(a, acik_sn)
        veri = {
            "ag": ssid,
            "guncelleme": _zaman(simdi),
            "puan_10_uzerinden": veri.pop("puan"),
            **veri,
            "ilk_gorulme": _zaman(a["ilk"]),
            "son_gorulme": _zaman(a["son"]),
            "kesintiler": [
                {"baslangic": _zaman(k["bas"]),
                 "bitis": _zaman(k["bit"]) if k["bit"] else "devam ediyor",
                 "sure_sn": (k["bit"] or simdi) - k["bas"],
                 "neden": NEDEN_ADI.get(k["neden"], k["neden"])}
                for k in depo.kesintiler_ag(ssid, 200)],
            "not": ("Puan 7'den başlar; son 24 saatteki (sıfırlandıysa sonrasındaki) kesinti oranı, paket kaybı, "
                    "ortalama gecikme, jitter ve Wi-Fi kopmaları puanı düşürür "
                    "(puan_kirilimi), iyi performans en çok 3 puan ekler (puan_kazanci). İzlenen süre 10 dakikadan azsa puan ön değerlendirmedir."),
        }
        yol = os.path.join(klasor, dosya_adi(ssid))
        gecici = yol + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        os.replace(gecici, yol)
        sayi += 1
    return sayi
