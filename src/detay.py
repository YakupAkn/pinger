"""Ağ ve kesinti ayrıntı sayfaları.

Kesintiler / Ağlar listesindeki bir satıra tıklanınca ana pencerenin içinde
açılan, geri dönülebilen detay sayfaları.
"""
import time

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

import ag
import tema
from tema import font
from widgets import KesintiListesi, MetinDugme

AA = QPainter.RenderHint.Antialiasing
SOL = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
SAG = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

KAYDIRMA_QSS = """
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px 0; }
QScrollBar::handle:vertical { background: rgba(255,255,255,0.13);
    border-radius: 3px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: rgba(255,255,255,0.24); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""

KART_QSS = ("QFrame#kart { background: rgba(255,255,255,0.035);"
            " border: 1px solid rgba(255,255,255,0.07); border-radius: 14px; }")


def _etiket(metin, piksel, renk, agirlik=QFont.Weight.Normal):
    l = QLabel(metin)
    l.setFont(font(piksel, agirlik))
    l.setStyleSheet(f"color: {QColor(renk).name()}; background: transparent;")
    return l


def _kart(baslik, deger, birim="", renk=tema.METIN):
    f = QFrame()
    f.setObjectName("kart")
    f.setStyleSheet(KART_QSS)
    f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(14, 10, 14, 12)
    lay.setSpacing(2)
    lay.addWidget(_etiket(baslik.upper(), 10, tema.SOLUK, QFont.Weight.DemiBold))
    satir = QHBoxLayout()
    satir.setSpacing(4)
    d = _etiket(deger, 21, renk, QFont.Weight.Light)
    satir.addWidget(d)
    if birim:
        b = _etiket(birim, 11, tema.SOLUK)
        satir.addWidget(b, 0, Qt.AlignmentFlag.AlignBottom)
    satir.addStretch()
    lay.addLayout(satir)
    return f


def _ms(deger):
    if deger is None:
        return "—"
    return f"{deger:.1f}" if deger < 10 else f"{deger:.0f}"


class PuanDagilimi(QWidget):
    """Puanı düşüren (kırmızı) veya yükselten (yeşil) ölçütleri gösteren çubuklar."""

    SATIR = 23
    SIRA = [("kesinti", "Kesinti"), ("kayip", "Paket kaybı"),
            ("gecikme", "Gecikme"), ("jitter", "Jitter"), ("wifi", "Wi-Fi kopma")]
    KAZANC_SIRA = [("gecikme", "Düşük gecikme"), ("jitter", "Az dalgalanma"),
                   ("kayip", "Kayıpsız"), ("kesinti", "Kesintisiz")]
    RENK = {"kesinti": tema.KOTU, "kayip": tema.UYARI, "gecikme": tema.VURGU,
            "jitter": tema.VURGU, "wifi": tema.UYARI}

    def __init__(self, degerler, mod="ceza", parent=None):
        super().__init__(parent)
        self._degerler = degerler or {}
        self._mod = mod
        self._satirlar = self.KAZANC_SIRA if mod == "kazanc" else self.SIRA
        self.setMinimumHeight(self.SATIR * len(self._satirlar))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        kazanc = self._mod == "kazanc"
        for i, (anahtar, ad) in enumerate(self._satirlar):
            y = i * self.SATIR
            if kazanc:
                deger = max(0.0, float(self._degerler.get(anahtar, 0.0)))
                ust = ag.KAZANC[anahtar]
                renk = tema.IYI
                isaret = "+"
            else:
                deger = max(0.0, -float(self._degerler.get(anahtar, 0.0)))
                ust = ag.AGIRLIK[anahtar]
                renk = self.RENK[anahtar]
                isaret = "−"
            p.setFont(font(11))
            p.setPen(tema.SOLUK)
            p.drawText(QRectF(0, y, 92, self.SATIR), SOL, ad)

            x0, x1 = 96, max(150, w - 52)
            yol = QRectF(x0, y + self.SATIR / 2 - 2, x1 - x0, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 18))
            p.drawRoundedRect(yol, 2, 2)
            if deger > 0:
                dolgu = QRectF(x0, yol.top(), (x1 - x0) * min(1.0, deger / ust), 4)
                p.setBrush(renk)
                p.drawRoundedRect(dolgu, 2, 2)

            p.setFont(font(11, QFont.Weight.DemiBold))
            p.setPen(renk if deger > 0 else tema.SILIK)
            p.drawText(QRectF(w - 46, y, 46, self.SATIR), SAG,
                       "0" if deger <= 0 else f"{isaret}{deger:.1f}")
        p.end()


class _Detay(QWidget):
    """Ortak iskelet: geri düğmesi, başlık, alt başlık ve kaydırılabilir gövde."""

    geri_istendi = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        dis = QVBoxLayout(self)
        dis.setContentsMargins(0, 0, 0, 0)
        dis.setSpacing(0)

        ust = QHBoxLayout()
        self.geri = MetinDugme("‹  Geri")
        self.geri.tiklandi.connect(self.geri_istendi)
        ust.addWidget(self.geri)
        ust.addStretch()
        dis.addLayout(ust)
        dis.addSpacing(10)

        self.baslik = _etiket("", 22, tema.METIN, QFont.Weight.DemiBold)
        self.baslik.setWordWrap(True)
        dis.addWidget(self.baslik)
        dis.addSpacing(2)
        self.alt = _etiket("", 12, tema.SOLUK)
        self.alt.setWordWrap(True)
        dis.addWidget(self.alt)
        dis.addSpacing(12)

        self.alan = QScrollArea()
        self.alan.setWidgetResizable(True)
        self.alan.setFrameShape(QScrollArea.Shape.NoFrame)
        self.alan.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.alan.setStyleSheet(KAYDIRMA_QSS)
        self.alan.viewport().setAutoFillBackground(False)
        self.alan.viewport().setStyleSheet("background: transparent;")
        self.icerik = QWidget()
        self.icerik.setStyleSheet("background: transparent;")
        self.govde = QVBoxLayout(self.icerik)
        self.govde.setContentsMargins(0, 0, 10, 8)
        self.govde.setSpacing(12)
        self.alan.setWidget(self.icerik)
        dis.addWidget(self.alan, 1)

    def _ara_baslik(self, metin):
        l = _etiket(metin, 13, tema.METIN, QFont.Weight.DemiBold)
        l.setContentsMargins(2, 6, 0, 0)
        self.govde.addWidget(l)
        return l

    def _grid(self, kartlar, sutun=4):
        tut = QGridLayout()
        tut.setHorizontalSpacing(12)
        tut.setVerticalSpacing(12)
        for i, k in enumerate(kartlar):
            tut.addWidget(k, i // sutun, i % sutun)
        for s in range(sutun):
            tut.setColumnStretch(s, 1)
        self.govde.addLayout(tut)


class AgDetayi(_Detay):
    """Bir Wi-Fi ağının puanı, ölçümleri ve kesinti geçmişi."""

    kesinti_secildi = Signal(object)

    def __init__(self, ssid, depo, parent=None):
        super().__init__(parent)
        self.ssid = ssid
        a = depo.ag_sayaclari().get(ssid)
        if not a:
            self.baslik.setText(ssid or "Ağ")
            self.alt.setText("Bu ağa ait veri bulunamadı.")
            return
        acik = depo.acik_kesinti_bilgisi()
        acik_sn = acik[1] if acik and acik[0] == ssid else 0
        o = ag.ozet(a, acik_sn)
        aktif = depo.simdiki_ag == ssid

        self.baslik.setText(ssid)
        alt = ("Şu an bağlı · " if aktif else "") + (
            f"İlk görülme {tema.zaman_metni(a['ilk'])}  ·  "
            f"Son görülme {tema.zaman_metni(a['son'])}")
        self.alt.setText(alt)

        # puan ve kırılımı
        skor = QFrame()
        skor.setObjectName("kart")
        skor.setStyleSheet(KART_QSS)
        skor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sh = QHBoxLayout(skor)
        sh.setContentsMargins(20, 14, 20, 16)
        sh.setSpacing(26)

        sol = QVBoxLayout()
        sol.setSpacing(0)
        puan_satir = QHBoxLayout()
        puan_satir.setSpacing(5)
        renk = tema.puan_rengi(o["puan"])
        puan_satir.addWidget(_etiket(tema.puan_metni(o["puan"]), 52, renk,
                                     QFont.Weight.Light))
        on = _etiket("/10", 15, tema.SOLUK)
        on.setContentsMargins(0, 0, 0, 10)
        puan_satir.addWidget(on, 0, Qt.AlignmentFlag.AlignBottom)
        puan_satir.addStretch()
        sol.addLayout(puan_satir)
        sol.addWidget(_etiket("AĞ PUANI", 10, tema.SOLUK, QFont.Weight.DemiBold))
        if o["puan_guvenilir"]:
            sol.addWidget(_etiket("Son 24 saat değerlendirildi", 11, tema.SILIK))
        else:
            sol.addWidget(_etiket("Ön değerlendirme · 10 dk'dan az izlendi",
                                  11, tema.UYARI))
        sol.addStretch()
        sol_kap = QWidget()
        sol_kap.setLayout(sol)
        sol_kap.setFixedWidth(190)
        sh.addWidget(sol_kap)

        def bolum(baslik, baslik_rengi, widget):
            v = QVBoxLayout()
            v.setSpacing(4)
            v.addWidget(_etiket(baslik, 10, baslik_rengi, QFont.Weight.DemiBold))
            v.addWidget(widget)
            v.addStretch()
            return v

        sag = QHBoxLayout()
        sag.setSpacing(20)
        sag.addLayout(bolum("PUAN DÜŞÜRENLER", tema.SOLUK,
                            PuanDagilimi(o["puan_kirilimi"], "ceza")), 1)
        sag.addLayout(bolum("PUAN YÜKSELTENLER", tema.IYI,
                            PuanDagilimi(o["puan_kazanci"], "kazanc")), 1)
        sag_kap = QWidget()
        sag_kap.setLayout(sag)
        sh.addWidget(sag_kap, 1)
        self.govde.addWidget(skor)

        # ölçüm kartları
        def sure(sn):
            return tema.sure_metni(sn) if sn and sn > 0 else "Yok"

        kayip = o["paket_kaybi_yuzde"]
        kartlar = [
            _kart("Ortalama gecikme", _ms(o["ortalama_ping_ms"]),
                  "" if o["ortalama_ping_ms"] is None else "ms"),
            _kart("En yüksek gecikme", _ms(o["en_yuksek_ping_ms"]),
                  "" if o["en_yuksek_ping_ms"] is None else "ms"),
            _kart("Jitter", _ms(o["jitter_ms"]),
                  "" if o["jitter_ms"] is None else "ms"),
            _kart("Paket kaybı",
                  "—" if kayip is None else ("0" if kayip == 0 else f"{kayip:.1f}"),
                  "" if kayip is None else "%",
                  tema.METIN if kayip is None or kayip <= 2 else
                  tema.KOTU if kayip > 10 else tema.UYARI),
            _kart("Ağ geçidi ort.", _ms(o["ag_gecidi_ort_ms"]),
                  "" if o["ag_gecidi_ort_ms"] is None else "ms"),
            _kart("İzlenen süre", tema.sure_metni(o["izlenen_saat"] * 3600)),
            _kart("Kopuk süre", sure(o["kopuk_saat"] * 3600),
                  f"%{o['kopuk_yuzde']:.1f}"),
            _kart("En uzun kesinti", sure(o["en_uzun_kesinti_sn"])),
            _kart("Kesinti sayısı", str(o["kesinti_sayisi"]), "kayıt"),
            _kart("Wi-Fi kopma", str(o["wifi_kopma_sayisi"]), "kez"),
            _kart("Ölçüm sayısı", str(o["olcum_sayisi"]), "adet"),
            _kart("Puan güveni", "Güvenilir" if o["puan_guvenilir"] else "Ön değerlendirme",
                  "", tema.IYI if o["puan_guvenilir"] else tema.UYARI),
        ]
        self._grid(kartlar)

        # kesinti geçmişi
        self._ara_baslik(f"Bu ağdaki kesintiler ({o['kesinti_sayisi']})")
        liste = KesintiListesi()
        kayitlar = depo.kesintiler_ag(ssid)
        for k in kayitlar:
            k["ag"] = ssid
        liste.ata(kayitlar)
        liste.secildi.connect(self.kesinti_secildi)
        self.govde.addWidget(liste)

        not_metni = _etiket(
            "Puan 10'dan başlar. Son 24 saatteki kesinti oranı, paket kaybı, "
            "ortalama gecikme, jitter ve Wi-Fi kopmaları puanı düşürür; düşük "
            "gecikme, az dalgalanma, kayıpsız ve kesintisiz bağlantı puanı geri "
            "kazandırır (en çok +2 puan, toplam 10 ile sınırlı).", 11, tema.SILIK)
        not_metni.setWordWrap(True)
        self.govde.addWidget(not_metni)
        self.govde.addStretch()


class KesintiDetayi(_Detay):
    """Tek bir kesintinin zamanı, süresi, nedeni ve ölçüm bağlamı."""

    ag_secildi = Signal(str)

    def __init__(self, k, depo, parent=None):
        super().__init__(parent)
        self._k = dict(k)
        self._bas = k["bas"]
        self._suruyor = k["bit"] is None
        self._bit = int(time.time()) if self._suruyor else k["bit"]
        neden = k.get("neden", "bilinmiyor")
        ag_adi = k.get("ag")

        self.baslik.setText("Kesinti ayrıntısı")
        neden_metni = tema.NEDEN_ETIKET.get(neden, "Bağlantı koptu")
        self.alt.setText(neden_metni + (f"  ·  {ag_adi}" if ag_adi else ""))

        # büyük süre kartı
        sure_kutu = QFrame()
        sure_kutu.setObjectName("kart")
        sure_kutu.setStyleSheet(KART_QSS)
        sure_kutu.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sh = QHBoxLayout(sure_kutu)
        sh.setContentsMargins(20, 14, 20, 16)
        sh.setSpacing(24)
        sol = QVBoxLayout()
        sol.setSpacing(0)
        self._sure_et = _etiket(tema.sure_metni(self._bit - self._bas), 40,
                                tema.KOTU, QFont.Weight.Light)
        sol.addWidget(self._sure_et)
        sol.addWidget(_etiket("KESİNTİ SÜRESİ", 10, tema.SOLUK, QFont.Weight.DemiBold))
        sol_kap = QWidget()
        sol_kap.setLayout(sol)
        sh.addWidget(sol_kap)

        sag = QVBoxLayout()
        sag.setSpacing(4)
        satir = QHBoxLayout()
        satir.addWidget(_etiket(tema.zaman_metni(self._bas), 14, tema.METIN,
                                QFont.Weight.DemiBold))
        satir.addWidget(_etiket("→", 14, tema.SILIK))
        if self._suruyor:
            self._bitis_et = _etiket("devam ediyor", 14, tema.KOTU,
                                     QFont.Weight.DemiBold)
        else:
            self._bitis_et = _etiket(tema.zaman_metni(self._bit), 14, tema.METIN,
                                     QFont.Weight.DemiBold)
        satir.addWidget(self._bitis_et)
        satir.addStretch()
        sag.addLayout(satir)
        durum = "Hâlâ sürüyor" if self._suruyor else "Sonlandı"
        sag.addWidget(_etiket(durum, 11, tema.SOLUK))
        sag.addStretch()
        sag_kap = QWidget()
        sag_kap.setLayout(sag)
        sh.addWidget(sag_kap, 1)
        self.govde.addWidget(sure_kutu)

        bag = depo.kesinti_baglam(k["bas"], k["bit"])

        def yanit(veri):
            if not veri:
                return "—", ""
            ts, ms = veri
            return f"{ms:.0f} ms", tema.zaman_metni(ts)

        onceki, onceki_z = yanit(bag["onceki"])
        sonraki, sonraki_z = yanit(bag["sonraki"])
        kartlar = [
            _kart("Neden", neden_metni.split(" (")[0],
                  "", tema.UYARI if neden == "yerel" else tema.KOTU),
            _kart("Ağ", ag_adi or "—"),
            _kart("Kesinti öncesi son yanıt", onceki, "", tema.METIN),
            _kart("Kesinti sonrası ilk yanıt", sonraki, "", tema.METIN),
            _kart("Kesinti sırasında ölçüm", str(bag["olcum"]), "adet"),
            _kart("Yanıtsız ölçüm", str(bag["yanitsiz"]), "adet", tema.KOTU),
        ]
        self._grid(kartlar, 3)

        aciklama = {
            "wifi": ("Cihaz bu sırada bir Wi-Fi ağına bağlı değildi. Wi-Fi kapatılmış, "
                     "menzil dışına çıkılmış ya da adaptör bağlantısı kopmuş olabilir. "
                     "Kopma, son bağlı olunan ağın hanesine yazılır."),
            "yerel": ("Modem/router (ağ geçidi) yanıt vermedi. Sorun yerel ağda: "
                      "modem, kablo veya Wi-Fi bağlantısında olabilir. İnternet servis "
                      "sağlayıcısı bu sırada erişilebilir olsa bile cihaz modeme ulaşamadı."),
            "internet": ("Modem/router yanıt veriyordu ancak dış sunuculara erişilemedi. "
                         "Sorun büyük olasılıkla internet servis sağlayıcısında; modem "
                         "bağlantısı ayakta kaldı."),
            "bilinmiyor": ("Kesinti sırasında ağ geçidinin yanıt verip vermediği "
                           "belirlenemedi. Bu nedenle kaynak yerel ağ ya da servis "
                           "sağlayıcısı olabilir."),
        }.get(neden, "Bağlantı koptu.")
        if onceki_z or sonraki_z:
            aciklama += (f"  Son başarılı ölçüm {onceki_z or '—'}, "
                         f"ilk başarılı ölçüm {sonraki_z or '—'}.")
        kutu = QFrame()
        kutu.setObjectName("kart")
        kutu.setStyleSheet(KART_QSS)
        kl = QVBoxLayout(kutu)
        kl.setContentsMargins(18, 14, 18, 16)
        kl.setSpacing(6)
        kl.addWidget(_etiket("BU NE ANLAMA GELİYOR?", 10, tema.SOLUK,
                             QFont.Weight.DemiBold))
        metin = _etiket(aciklama, 12, tema.SOLUK)
        metin.setWordWrap(True)
        kl.addWidget(metin)
        self.govde.addWidget(kutu)

        if ag_adi:
            baglanti = QHBoxLayout()
            link = MetinDugme("Ağ ayrıntısını aç  →")
            link.tiklandi.connect(lambda: self.ag_secildi.emit(ag_adi))
            baglanti.addWidget(link)
            baglanti.addStretch()
            self.govde.addLayout(baglanti)

        self.govde.addStretch()

    def tik(self):
        if self._suruyor:
            self._sure_et.setText(tema.sure_metni(time.time() - self._bas))
