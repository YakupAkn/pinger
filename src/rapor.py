"""Kesinti raporu ve tek kayıt dışa aktarma (CSV/JSON/HTML)."""
import csv
import html
import io
import json
import re
import time

import ag
import tema

NEDEN = {
    "wifi": "Wi-Fi bağlantısı koptu (cihaz ağa bağlı değildi)",
    "internet": "İnternet servis sağlayıcısı (modem çalışıyor, internet yok)",
    "yerel": "Yerel ağ (modem/router veya Wi-Fi)",
    "bilinmiyor": "Belirlenemedi",
}

CSS = """
*{box-sizing:border-box}
body{font-family:"Segoe UI",Arial,sans-serif;color:#1b2430;background:#f4f6f9;margin:0;padding:40px 16px}
.sayfa{max-width:860px;margin:0 auto;background:#fff;border-radius:16px;padding:40px 44px;
box-shadow:0 8px 40px rgba(20,30,50,.08)}
h1{font-size:26px;margin:0 0 4px}
.alt{color:#6b7686;font-size:14px;margin-bottom:30px}
.ozet{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:34px}
.kutu{border:1px solid #e6eaf0;border-radius:12px;padding:14px 16px}
.kutu b{display:block;font-size:24px;font-weight:600;margin-top:4px}
.kutu span{font-size:11px;letter-spacing:.08em;color:#6b7686}
h2{font-size:16px;margin:0 0 12px}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-size:11px;letter-spacing:.08em;color:#6b7686;padding:8px 10px;border-bottom:2px solid #e6eaf0}
td{padding:10px;border-bottom:1px solid #eef1f5}
tr:nth-child(even) td{background:#fafbfc}
.puan{font-weight:600}.iyi{color:#059669}.uyari{color:#b45309}.kotu{color:#dc2626}
.kirmizi td{color:#b91c1c}
.bos{padding:26px;text-align:center;color:#6b7686;border:1px dashed #d5dbe4;border-radius:12px}
.not{margin-top:30px;font-size:12px;color:#6b7686;line-height:1.6}
@media print{body{background:#fff;padding:0}.sayfa{box-shadow:none;padding:0}}
"""


def _t(ts):
    return time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(ts))


def olustur(depo):
    simdi = int(time.time())
    ozet = depo.ozet()
    liste = list(reversed(depo.kesintiler(100000)))  # eskiden yeniye
    toplam = 0
    en_uzun = 0
    for k in liste:
        sure = (k["bit"] if k["bit"] is not None else simdi) - k["bas"]
        toplam += sure
        en_uzun = max(en_uzun, sure)

    if ozet["ilk"]:
        donem = f"{_t(ozet['ilk'])} – {_t(ozet['son'])}"
    else:
        donem = "Henüz ölçüm yok"

    satirlar = []
    for k in liste:
        suruyor = k["bit"] is None
        bit = simdi if suruyor else k["bit"]
        satirlar.append(
            '<tr%s><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                ' class="kirmizi"' if k["neden"] == "wifi" else "",
                html.escape(k.get("ag") or "—"),
                _t(k["bas"]),
                "devam ediyor" if suruyor else _t(bit),
                html.escape(tema.sure_metni(bit - k["bas"])),
                html.escape(NEDEN.get(k["neden"], NEDEN["bilinmiyor"]))))
    if satirlar:
        tablo = ("<table><tr><th>AĞ</th><th>BAŞLANGIÇ</th><th>BİTİŞ</th><th>SÜRE</th>"
                 "<th>OLASI NEDEN</th></tr>" + "".join(satirlar) + "</table>")
    else:
        tablo = '<div class="bos">Bu dönemde kayıtlı kesinti yok.</div>'

    def kutu(baslik, deger):
        return '<div class="kutu"><span>%s</span><b>%s</b></div>' % (
            html.escape(baslik), html.escape(deger))

    ag_satir = []
    acik_k = depo.acik_kesinti_bilgisi()
    for ssid, a in sorted(depo.ag_sayaclari().items(), key=lambda x: -(x[1]["son"] or 0)):
        o = ag.ozet(a, acik_k[1] if acik_k and acik_k[0] == ssid else 0)
        ag_satir.append(
            "<tr><td>%s</td><td class=\"puan %s\">%s / 10</td><td>%s</td><td>%s</td>"
            "<td>%s</td><td>%s</td><td>%s</td></tr>" % (
                html.escape(ssid), ag.puan_rengi_kodu(o["puan"]), tema.puan_metni(o["puan"]),
                "—" if o["ortalama_ping_ms"] is None else "%.0f ms" % o["ortalama_ping_ms"],
                "—" if o["jitter_ms"] is None else "%.1f ms" % o["jitter_ms"],
                "%.2f sa (%%%.1f)" % (o["kopuk_saat"], o["kopuk_yuzde"]),
                o["kesinti_sayisi"], o["wifi_kopma_sayisi"]))
    ag_tablo = ("<h2>Ağlar</h2><table><tr><th>AĞ</th><th>PUAN</th><th>ORT. PING</th>"
                "<th>JITTER</th><th>KOPUK SÜRE</th><th>KESİNTİ</th><th>WI-FI KOPMA</th></tr>"
                + "".join(ag_satir) + "</table><br>") if ag_satir else ""

    ort = "—" if ozet["ort"] is None else "%.0f ms" % ozet["ort"]
    kayip = "—" if ozet["kayip"] is None else "%.1f %%" % ozet["kayip"]
    govde = (
        "<h1>Bağlantı raporu</h1>"
        '<div class="alt">Pinger · %s · oluşturulma: %s</div>' % (html.escape(donem), _t(simdi))
        + '<div class="ozet">'
        + kutu("KESİNTİ SAYISI", str(len(liste)))
        + kutu("TOPLAM KESİNTİ", tema.sure_metni(toplam) if toplam else "Yok")
        + kutu("EN UZUN KESİNTİ", tema.sure_metni(en_uzun) if en_uzun else "Yok")
        + kutu("ORT. GECİKME", ort)
        + "</div>"
        + ag_tablo + "<h2>Kesintiler</h2>" + tablo
        + '<div class="not">Ölçüm yöntemi: her 3 saniyede Cloudflare (1.1.1.1), Google (8.8.8.8) '
          "ve Quad9 (9.9.9.9) sunucularına TCP bağlantısı kurulur; üçü de yanıt vermezse ölçüm "
          "başarısız sayılır. Üst üste 3 başarısız ölçüm kesinti olarak kaydedilir. "
          "Genel paket kaybı: %s. &quot;Olası neden&quot;, modemin (ağ geçidi) o sırada yanıt "
          "verip vermediğine göre tahmin edilir.</div>" % html.escape(kayip)
    )
    return ("<!doctype html><html lang=\"tr\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>Pinger - Bağlantı raporu</title><style>" + CSS + "</style></head>"
            "<body><div class=\"sayfa\">" + govde + "</div></body></html>")


# =============================================================== dışa aktarma
BICIMLER = {"csv": "CSV", "json": "JSON", "html": "HTML"}


def _slug(metin):
    s = "".join(c if c.isalnum() else "-" for c in (metin or "").lower())
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "kayit"


def _zaman(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


def _csv(satirlar):
    """Excel'in Türkçe karakterleri doğru açması için BOM ekler."""
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(satirlar)
    return "\ufeff" + buf.getvalue()


def ag_verisi(ssid, depo):
    """Bir ağın özeti ve kesinti geçmişi (dışa aktarma için)."""
    a = depo.ag_sayaclari().get(ssid)
    if not a:
        return None
    acik = depo.acik_kesinti_bilgisi()
    acik_sn = acik[1] if acik and acik[0] == ssid else 0
    return {"ag": ssid, "olusturma": int(time.time()),
            "ozet": ag.ozet(a, acik_sn), "kesintiler": depo.kesintiler_ag(ssid)}


def kesinti_verisi(k, depo):
    """Tek bir kesintinin bağlamıyla birlikte dışa aktarma kaydı."""
    bas = k["bas"]
    bit = int(time.time()) if k.get("bit") is None else k["bit"]
    bag = depo.kesinti_baglam(bas, k.get("bit"))
    neden = k.get("neden", "bilinmiyor")

    def yanit(v):
        if not v:
            return None
        return {"zaman": v[0], "ms": round(v[1], 1)}

    return {"ag": k.get("ag"), "baslangic": bas,
            "bitis": None if k.get("bit") is None else k["bit"],
            "sure_sn": bit - bas, "suruyor": k.get("bit") is None,
            "neden": neden, "neden_aciklama": NEDEN.get(neden, NEDEN["bilinmiyor"]),
            "not": k.get("not") or "",
            "onceki_olcum": yanit(bag["onceki"]), "sonraki_olcum": yanit(bag["sonraki"]),
            "olcum_sayisi": bag["olcum"], "yanitsiz_olcum": bag["yanitsiz"],
            "olusturma": int(time.time())}


def _ag_satirlari(veri):
    o = veri["ozet"]
    dusuren = "; ".join(f"{k} {v:.2f}" for k, v in o["puan_kirilimi"].items() if v)
    return {
        "ag": veri["ag"], "puan": o["puan"],
        "izlenen_saat": o["izlenen_saat"], "kopuk_saat": o["kopuk_saat"],
        "kopuk_yuzde": o["kopuk_yuzde"], "kesinti_sayisi": o["kesinti_sayisi"],
        "ortalama_ping_ms": o["ortalama_ping_ms"], "jitter_ms": o["jitter_ms"],
        "paket_kaybi_yuzde": o["paket_kaybi_yuzde"],
        "puan_dusurenler": dusuren,
        **{k: o[k] for k in ("olcum_puani", "deneyim_puani", "yerel_puani", "isp_puani",
                             "aksam_puani", "gece_puani", "medyan_ping_ms", "p95_ping_ms")},
    }


def _ag_csv(veri):
    s = _ag_satirlari(veri)
    basliklar = list(s) + ["kesinti_baslangic", "kesinti_bitis", "kesinti_sure_sn",
                           "kesinti_neden"]
    satirlar = [basliklar]
    kayitlar = veri["kesintiler"] or [None]
    for k in kayitlar:
        satir = [s[b] for b in s]
        if k is None:
            satir += ["", "", "", ""]
        else:
            bit = k["bit"] if k["bit"] is not None else int(time.time())
            satir += [_zaman(k["bas"]),
                      "sürüyor" if k["bit"] is None else _zaman(bit),
                      bit - k["bas"], k["neden"]]
        satirlar.append(satir)
    return _csv(satirlar)


def _ag_json(veri):
    return json.dumps(veri, ensure_ascii=False, indent=2)


def _kesinti_csv(veri):
    o = veri["onceki_olcum"] or {}
    s = veri["sonraki_olcum"] or {}
    basliklar = ["ag", "baslangic", "bitis", "sure_sn", "suruyor", "neden",
                 "neden_aciklama", "not", "onceki_olcum_ms", "onceki_olcum_zamani",
                 "sonraki_olcum_ms", "sonraki_olcum_zamani", "olcum_sayisi",
                 "yanitsiz_olcum"]
    satir = [veri["ag"] or "", _zaman(veri["baslangic"]),
             "sürüyor" if veri["suruyor"] else _zaman(veri["bitis"]),
             veri["sure_sn"], "evet" if veri["suruyor"] else "hayır", veri["neden"],
             veri["neden_aciklama"], veri["not"], o.get("ms", ""),
             _zaman(o["zaman"]) if o else "", s.get("ms", ""),
             _zaman(s["zaman"]) if s else "", veri["olcum_sayisi"],
             veri["yanitsiz_olcum"]]
    return _csv([basliklar, satir])


def _kesinti_json(veri):
    return json.dumps(veri, ensure_ascii=False, indent=2)


def _html_sayfa(baslik, alt, govde):
    return ("<!doctype html><html lang=\"tr\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>" + html.escape(baslik) + "</title><style>" + CSS +
            "</style></head><body><div class=\"sayfa\"><h1>" + html.escape(baslik) +
            "</h1><div class=\"alt\">" + html.escape(alt) + "</div>" + govde +
            '<div class="not">Pinger tarafından oluşturuldu · ' +
            html.escape(_zaman(int(time.time()))) + "</div></div></body></html>")


def _kutu(baslik, deger):
    return '<div class="kutu"><span>%s</span><b>%s</b></div>' % (
        html.escape(baslik), html.escape(deger))


def _ag_html(veri):
    o = veri["ozet"]
    kayitlar = veri["kesintiler"]
    satirlar = []
    for k in kayitlar:
        bit = k["bit"] if k["bit"] is not None else int(time.time())
        satirlar.append(
            "<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                _zaman(k["bas"]),
                "sürüyor" if k["bit"] is None else _zaman(bit),
                html.escape(tema.sure_metni(bit - k["bas"])),
                html.escape(NEDEN.get(k["neden"], NEDEN["bilinmiyor"]))))
    tablo = ("<h2>Kesintiler</h2><table><tr><th>BAŞLANGIÇ</th><th>BİTİŞ</th>"
             "<th>SÜRE</th><th>OLASI NEDEN</th></tr>" + "".join(satirlar) +
             "</table>") if satirlar else (
             "<h2>Kesintiler</h2><div class=\"bos\">Bu ağda kayıtlı kesinti yok.</div>")

    def ms(v):
        return "—" if v is None else f"{v:.0f} ms"

    govde = ('<div class="ozet">'
             + _kutu("PUAN", tema.puan_metni(o["puan"]) + " / 10")
             + _kutu("ORT. PING", ms(o["ortalama_ping_ms"]))
             + _kutu("JITTER", ms(o["jitter_ms"]))
             + _kutu("KESİNTİ", str(o["kesinti_sayisi"]))
             + "</div>"
             + '<div class="ozet">'
             + _kutu("İZLENEN", f'{o["izlenen_saat"]:.1f} sa')
             + _kutu("KOPUK", f'{o["kopuk_saat"]:.1f} sa (%{o["kopuk_yuzde"]:.1f})')
             + _kutu("EN UZUN", tema.sure_metni(o["en_uzun_kesinti_sn"]))
             + _kutu("PAKET KAYBI", "—" if o["paket_kaybi_yuzde"] is None
                     else f'{o["paket_kaybi_yuzde"]:.1f} %')
             + "</div>" + tablo)
    return _html_sayfa(f"{veri['ag']} · ağ raporu",
                       "Son 24 saat değerlendirmesi", govde)


def _kesinti_html(veri):
    o = veri["onceki_olcum"]
    s = veri["sonraki_olcum"]

    def ms(v):
        return "—" if not v else f'{v["ms"]:.0f} ms'

    def zaman(v):
        return "—" if not v else _zaman(v["zaman"])

    govde = ('<div class="ozet">'
             + _kutu("SÜRE", tema.sure_metni(veri["sure_sn"]))
             + _kutu("DURUM", "Sürüyor" if veri["suruyor"] else "Sonlandı")
             + _kutu("AĞ", veri["ag"] or "—")
             + _kutu("ÖLÇÜM", str(veri["olcum_sayisi"]))
             + "</div>"
             + "<h2>Zaman çizelgesi</h2><table>"
             + "<tr><th>OLAY</th><th>ZAMAN</th><th>GECİKME</th></tr>"
             + "<tr><td>Kesinti öncesi son yanıt</td><td>" + zaman(o) +
             "</td><td>" + ms(o) + "</td></tr>"
             + '<tr class="kirmizi"><td>Kesinti başlangıcı</td><td>' +
             _zaman(veri["baslangic"]) + "</td><td>—</td></tr>"
             + ('<tr class="kirmizi"><td>Hâlâ sürüyor</td><td>—</td><td>—</td></tr>'
                if veri["suruyor"] else
                '<tr class="kirmizi"><td>Kesinti bitişi</td><td>' +
                _zaman(veri["bitis"]) + "</td><td>—</td></tr>")
             + "<tr><td>Kesinti sonrası ilk yanıt</td><td>" + zaman(s) +
             "</td><td>" + ms(s) + "</td></tr></table>"
             + "<h2>Olası neden</h2><p>" + html.escape(veri["neden_aciklama"]) +
             "</p>"
             + ("<h2>Not</h2><p>" + html.escape(veri["not"]) + "</p>"
                if veri.get("not") else ""))
    return _html_sayfa("Kesinti ayrıntısı", _zaman(veri["baslangic"]), govde)


def disa_aktar(tur, nesne, depo, bicim):
    """(dosya adı, dosya içeriği) döndürür. tur: 'ag' veya 'kesinti'."""
    if tur == "ag":
        veri = ag_verisi(nesne, depo)
        if veri is None:
            raise ValueError("Bu ağa ait veri bulunamadı.")
        taban = "pinger-ag-" + _slug(nesne)
        uret = {"csv": _ag_csv, "json": _ag_json, "html": _ag_html}[bicim]
    else:
        veri = kesinti_verisi(nesne, depo)
        taban = "pinger-kesinti-" + time.strftime(
            "%Y%m%d-%H%M", time.localtime(veri["baslangic"]))
        uret = {"csv": _kesinti_csv, "json": _kesinti_json,
                "html": _kesinti_html}[bicim]
    return f"{taban}.{bicim}", uret(veri)


# =============================================================== haftalık özet
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]


def haftalik_ozet(depo, gun=7):
    """Son N günün kesinti ve ağ özeti."""
    simdi = int(time.time())
    t0 = simdi - gun * 86400
    kesintiler = [k for k in depo.kesintiler(100000)
                  if (k["bit"] if k["bit"] is not None else simdi) >= t0]

    toplam, en_uzun = 0, 0
    gunler = {}
    for k in kesintiler:
        bas = max(k["bas"], t0)
        bit = k["bit"] if k["bit"] is not None else simdi
        sure = max(0, bit - bas)
        toplam += sure
        en_uzun = max(en_uzun, sure)
        anahtar = time.strftime("%Y-%m-%d", time.localtime(bas))
        gunler[anahtar] = gunler.get(anahtar, 0) + sure

    en_kotu = max(gunler.items(), key=lambda x: x[1]) if gunler else None

    aglar = []
    for ssid, a in depo.ag_sayaclari().items():
        o = ag.ozet(a)
        aglar.append({"ag": ssid, "puan": o["puan"],
                      "kesinti": o["kesinti_sayisi"],
                      "guvenilir": o["puan_guvenilir"]})
    aglar.sort(key=lambda x: -x["puan"])

    return {"gun": gun, "kesinti_sayisi": len(kesintiler), "toplam_sn": toplam,
            "en_uzun_sn": en_uzun, "en_kotu_gun": en_kotu, "aglar": aglar}


def haftalik_ozet_metni(depo, gun=7):
    """Tepsi bildirimi (kısa) ve elle gösterim (uzun) metinlerini üretir."""
    o = haftalik_ozet(depo, gun)
    kisa = f"Son {gun} günde "
    if not o["kesinti_sayisi"]:
        kisa += "kesinti yok; bağlantı sorunsuz görünüyor."
    else:
        kisa += (f"{o['kesinti_sayisi']} kesinti, toplam "
                 f"{tema.sure_metni(o['toplam_sn'])}. ")
        if o["en_kotu_gun"]:
            tarih, sure = o["en_kotu_gun"]
            try:
                ad = GUNLER[time.strptime(tarih, "%Y-%m-%d").tm_wday]
            except ValueError:
                ad = tarih
            kisa += f"En çok {ad} ({tema.sure_metni(sure)})."
    if o["aglar"]:
        en_iyi = o["aglar"][0]
        kisa += f" En iyi ağ {en_iyi['ag']} ({tema.puan_metni(en_iyi['puan'])}/10)."

    satirlar = [f"Son {gun} gün: {o['kesinti_sayisi']} kesinti, "
                f"toplam {tema.sure_metni(o['toplam_sn'])}"
                if o["kesinti_sayisi"] else f"Son {gun} günde kesinti yok.",
                f"En uzun kesinti: {tema.sure_metni(o['en_uzun_sn'])}"
                if o["en_uzun_sn"] else "En uzun kesinti: yok",
                ""]
    if o["aglar"]:
        satirlar.append("Ağlar (son 24 saat puanı):")
        for a in o["aglar"][:8]:
            etiket = "güvenilir" if a["guvenilir"] else "ön değerlendirme"
            satirlar.append(f"  · {a['ag']}: {tema.puan_metni(a['puan'])}/10 · "
                            f"{a['kesinti']} kesinti · {etiket}")
    return {"baslik": "Haftalık özet", "kisa": kisa,
            "uzun": "\n".join(satirlar).strip()}
