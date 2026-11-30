"""Kesinti raporu: servis sağlayıcıya göndermeye uygun, tek dosyalık HTML."""
import html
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
