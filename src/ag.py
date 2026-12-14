"""Ağ bazlı özet: 10 üzerinden puan ve her ağ için ayrı JSON dosyası.

Ölçüm puanı, alt skorların (kesinti, kayıp, medyan, p95, jitter) ağırlıklı
geometrik ortalamasıdır. Az izlenen ağın puanı 5'e doğru çekilir. Kullanıcının
günlük deneyim puanı varsa sonuca DENEYIM_AGIRLIK oranında katılır.
"""
import hashlib
import json
import math
import os
import re
import time

NEDEN_ADI = {
    "wifi": "Wi-Fi bağlantısı koptu",
    "yerel": "Yerel ağ (modem/router)",
    "internet": "İnternet servis sağlayıcısı",
    "bilinmiyor": "Belirlenemedi",
}
GUVENILIR_SN = 2 * 3600   # bundan az izlenen ağın puanı "ön değerlendirme"
DENEYIM_AGIRLIK = 0.3     # kullanıcı puanının nihai puandaki payı
NOTR_PUAN = 5.0

AGIRLIK = {"kesinti": 0.30, "kayip": 0.25, "gecikme": 0.15, "tepe": 0.15, "jitter": 0.15}


def kesinti_katsayisi(sn):
    """Kısa kesinti daha az rahatsız eder."""
    return 0.3 if sn <= 10 else 0.6 if sn <= 30 else 1.0


def _egri(x, serbest, yari, us):
    """1 = kusursuz; serbest + yari değerinde 0.5. Hiçbir noktada doygunlaşmaz."""
    return max(0.01, 1.0 / (1.0 + (max(0.0, x - serbest) / yari) ** us))


def _birlestir(alt):
    """{ad: skor} -> 0-10 ağırlıklı geometrik ortalama (veri yoksa None)."""
    var = {k: v for k, v in alt.items() if v is not None}
    if not var:
        return None
    toplam = sum(AGIRLIK[k] for k in var)
    return 10.0 * math.exp(sum(AGIRLIK[k] * math.log(v) for k, v in var.items()) / toplam)


def _alt_skorlar(kopuk_yuzde, kayip, p50, p95, jit):
    return {
        "kesinti": _egri(kopuk_yuzde, 0, 2.0, 1.2),
        "kayip": None if kayip is None else _egri(kayip, 0, 5.0, 1.3),
        "gecikme": None if p50 is None else _egri(p50, 20, 100, 1.5),
        "tepe": None if p95 is None else _egri(p95, 60, 400, 1.2),
        "jitter": None if jit is None else _egri(jit, 5, 50, 1.2),
    }


def _guvenle(puan, izlenen):
    g = min(1.0, izlenen / GUVENILIR_SN)
    return g * puan + (1.0 - g) * NOTR_PUAN


def _kaynak_puani(p, alan):
    """'yerel' (Wi-Fi/modem) veya 'isp' puanı; ağ geçidi hiç yanıtlamadıysa None."""
    izlenen = p.get("izlenen_sn")
    if not izlenen or not p.get("gw_n") or p.get("yerel_hata") is None:
        return None
    gw = p["gw_topl"] / p["gw_n"]
    if alan == "yerel":
        hata, gecikme = p["yerel_hata"], _egri(gw, 5, 50, 1.5)
    else:
        hata = p["hata"] - p["yerel_hata"]
        gecikme = None if p.get("p50") is None else _egri(p["p50"] - gw, 20, 100, 1.5)
    puan = _birlestir({
        "kesinti": _egri(p["kopuk_" + alan] / izlenen * 100.0, 0, 2.0, 1.2),
        "kayip": _egri(hata / p["n"] * 100.0, 0, 5.0, 1.3),
        "gecikme": gecikme})
    return round(_guvenle(puan, izlenen), 1)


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

    p50, p95 = p.get("p50", ort), p.get("p95")
    agirlikli = p.get("kopuk_agirlikli", p["kopuk_sn"])
    if simdi_acik_sn > 0:
        agirlikli += simdi_acik_sn * kesinti_katsayisi(simdi_acik_sn)
    alt = _alt_skorlar(min(agirlikli, izlenen) / izlenen * 100.0 if izlenen else 0.0,
                       kayip, p50, p95, jit)

    ceza = dict.fromkeys(AGIRLIK, 0.0)
    olcum_puani = NOTR_PUAN
    if izlenen:
        ham = _birlestir(alt)
        olcum_puani = _guvenle(ham, izlenen)
        # kaybedilen puanı ölçütlere payları oranında dağıt
        pay = {k: -AGIRLIK[k] * math.log(v) for k, v in alt.items() if v is not None}
        toplam = sum(pay.values())
        if toplam > 0:
            ceza.update({k: (10.0 - ham) * v / toplam for k, v in pay.items()})

    deneyim = a.get("deneyim")
    puan = olcum_puani
    if deneyim is not None:
        puan = (1 - DENEYIM_AGIRLIK) * olcum_puani + DENEYIM_AGIRLIK * deneyim
    puan = round(max(0.0, min(10.0, puan)), 1)

    dilim = {}
    for ad, s in (p.get("dilim") or {}).items():
        dilim[ad] = ozet({**s, "ilk": a["ilk"], "son": a["son"]})["olcum_puani"]
    return {
        "puan": puan,
        "puan_guvenilir": izlenen >= GUVENILIR_SN,
        "olcum_puani": round(olcum_puani, 1),
        "deneyim_puani": None if deneyim is None else round(deneyim, 1),
        "yerel_puani": _kaynak_puani(p, "yerel"),
        "isp_puani": _kaynak_puani(p, "isp"),
        "aksam_puani": dilim.get("aksam"),
        "gece_puani": dilim.get("gece"),
        "medyan_ping_ms": None if p50 is None else round(p50, 1),
        "p95_ping_ms": None if p95 is None else round(p95, 1),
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
            "not": ("Ölçüm puanı alt skorların ağırlıklı geometrik ortalamasıdır "
                    "(puan_kirilimi: kaybedilen puanlar). Günlük deneyim puanı %30 etkiler. "
                    "2 saatten az izlenen ağın puanı ön değerlendirmedir."),
        }
        yol = os.path.join(klasor, dosya_adi(ssid))
        gecici = yol + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        os.replace(gecici, yol)
        sayi += 1
    return sayi
