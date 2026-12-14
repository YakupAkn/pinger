"""Ağ ve kesinti ayrıntı sayfaları.

Kesintiler / Ağlar listesindeki bir satıra tıklanınca ana pencerenin içinde
açılan, geri dönülebilen detay sayfaları.
"""
import os
import time

from PySide6.QtCore import (QPointF, QRectF, QStandardPaths, Qt, QUrl,
                            Signal)
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMenu,
                               QMessageBox, QPushButton, QScrollArea,
                               QSizePolicy, QToolButton, QVBoxLayout, QWidget)

import ag
import rapor
import tema
from tema import alfali, font
from widgets import Grafik, KesintiListesi, MetinDugme, sparkline_ciz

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

AKTAR_QSS = """
QToolButton { background: rgba(255,255,255,0.06); color: #F3F6FA;
    border: 1px solid rgba(255,255,255,0.12); border-radius: 8px;
    padding: 5px 12px; font-size: 12px; font-weight: 600; }
QToolButton:hover { background: rgba(255,255,255,0.12); }
QToolButton::menu-indicator { image: none; width: 0; }
"""

NOT_QSS = """
QLineEdit { background: rgba(255,255,255,0.05); color: #F3F6FA;
    border: 1px solid rgba(255,255,255,0.10); border-radius: 8px;
    padding: 7px 10px; font-size: 12px; }
QLineEdit:focus { border: 1px solid rgba(120,170,255,0.55); }
"""

PENCERE_QSS = """
QDialog { background: #151A24; }
QLabel { color: #F3F6FA; background: transparent; }
QLabel#alt { color: #8B95A7; font-size: 12px; }
QLabel#baslik { font-size: 19px; font-weight: 600; }
QPushButton { background: rgba(255,255,255,0.07); color: #F3F6FA;
    border: 1px solid rgba(255,255,255,0.12); border-radius: 9px;
    padding: 8px 18px; font-size: 12px; font-weight: 600; }
QPushButton:hover { background: rgba(255,255,255,0.13); }
""" + KAYDIRMA_QSS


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
            ("gecikme", "Gecikme"), ("tepe", "Ani gecikme"), ("jitter", "Jitter")]
    RENK = {"kesinti": tema.KOTU, "kayip": tema.UYARI, "gecikme": tema.VURGU,
            "tepe": tema.VURGU, "jitter": tema.VURGU}

    def __init__(self, degerler, parent=None):
        super().__init__(parent)
        self._degerler = degerler or {}
        self._satirlar = self.SIRA
        self.setMinimumHeight(self.SATIR * len(self._satirlar))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        for i, (anahtar, ad) in enumerate(self._satirlar):
            y = i * self.SATIR
            deger = max(0.0, -float(self._degerler.get(anahtar, 0.0)))
            ust = 5.0          # çubuk 5 puanlık kayıpta dolar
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


# Kullanım senaryoları: (başlık, örnekler, ölçütler, ağırlıklar)
# Ölçütler: (ideal, sınır) - ideal ve altı tam puan, sınır ve üstü sıfır.
UYGUNLUK = [
    ("Oyun", "Valorant · Minecraft",
     {"ping": (20, 60), "jitter": (3, 12), "kayip": (0, 1.0), "kopuk": (0, 1.0)},
     {"ping": 0.35, "jitter": 0.30, "kayip": 0.20, "kopuk": 0.15}),
    ("Görüntülü görüşme", "Zoom · Google Meet",
     {"ping": (30, 120), "jitter": (5, 25), "kayip": (0, 2.0), "kopuk": (0, 1.5)},
     {"ping": 0.25, "jitter": 0.25, "kayip": 0.25, "kopuk": 0.25}),
    ("4K video", "Netflix · YouTube",
     {"ping": (30, 150), "jitter": (8, 30), "kayip": (0, 1.5), "kopuk": (0, 1.0)},
     {"ping": 0.20, "jitter": 0.20, "kayip": 0.30, "kopuk": 0.30}),
    ("Günlük kullanım", "Tarayıcı · sosyal medya",
     {"ping": (50, 250), "jitter": (10, 50), "kayip": (0, 3.0), "kopuk": (0, 2.0)},
     {"ping": 0.20, "jitter": 0.20, "kayip": 0.30, "kopuk": 0.30}),
]


UYGUN_ESIK = 80    # bu puan ve üstü: Uygun
SINIR_ESIK = 55    # bu puan ve üstü: Sınırda, altı: Uygun değil


def _olcum_degeri(o, anahtar):
    return {"ping": o.get("ortalama_ping_ms"), "jitter": o.get("jitter_ms"),
            "kayip": o.get("paket_kaybi_yuzde"), "kopuk": o.get("kopuk_yuzde")}[anahtar]


def uygunluk_puani(o, olcutler, agirliklar):
    """Bir kullanım senaryosu için 0-100 arası uygunluk puanı (veri yoksa None)."""
    if not o.get("olcum_sayisi"):   # kopuk_yuzde ölçümsüz de 0 gelir, 100 puan sayılmasın
        return None
    toplam, agirlik = 0.0, 0.0
    for anahtar, (ideal, sinir) in olcutler.items():
        deger = _olcum_degeri(o, anahtar)
        if deger is None:
            continue
        oran = _olcut_orani(deger, ideal, sinir)
        w = agirliklar[anahtar]
        toplam += oran * w
        agirlik += w
    return None if agirlik <= 0 else toplam / agirlik * 100.0


def _olcut_orani(deger, ideal, sinir):
    oran = 1.0 - (max(0.0, deger) - ideal) / max(1e-9, sinir - ideal)
    return max(0.0, min(1.0, oran))


def uygunluk_durumu(puan):
    """(durum metni, renk) - eşikler UYGUN_ESIK / SINIR_ESIK."""
    if puan is None:
        return "Veri yok", tema.SILIK
    if round(puan) >= UYGUN_ESIK:
        return "Uygun", tema.IYI
    if round(puan) >= SINIR_ESIK:
        return "Sınırda", tema.UYARI
    return "Uygun değil", tema.KOTU


def _olcut_metni(anahtar, deger):
    if anahtar == "ping":
        return f"ortalama gecikme {_ms(deger)} ms"
    if anahtar == "jitter":
        return f"jitter {_ms(deger)} ms"
    if anahtar == "kayip":
        return f"paket kaybı %{deger:.1f}"
    return f"kesinti oranı %{deger:.1f}"


def sinirlayan_olcut(o, olcutler, agirliklar):
    """Senaryo puanını en çok düşüren ölçütün metni (belirgin bir düşüş yoksa None)."""
    mevcut = {a: _olcum_degeri(o, a) for a in olcutler}
    mevcut = {a: d for a, d in mevcut.items() if d is not None}
    toplam_w = sum(agirliklar[a] for a in mevcut)
    if toplam_w <= 0:
        return None
    en_kotu, en_kayip = None, 0.0
    for a, d in mevcut.items():
        ideal, sinir = olcutler[a]
        kayip = (1.0 - _olcut_orani(d, ideal, sinir)) * agirliklar[a] / toplam_w * 100.0
        if kayip > en_kayip:
            en_kotu, en_kayip = a, kayip
    if en_kotu is None or en_kayip < 1.0:   # 1 puandan az kayıp: söze değmez
        return None
    return _olcut_metni(en_kotu, mevcut[en_kotu])


def _icin(ad):
    """'Oyun' -> 'oyun için'; '4K video' büyük harfini korur."""
    return (ad if ad[0].isdigit() else ad[0].lower() + ad[1:]) + " için"


def _uygunluk_ozeti(o):
    """Bölüm başında tek bakışta sonuç: en uygun senaryo ve uygun olmayanlar."""
    puanlar = [(ad, uygunluk_puani(o, ol, ag)) for ad, _, ol, ag in UYGUNLUK]
    var = [(ad, p) for ad, p in puanlar if p is not None]
    if not var:
        baslik, renk, alt = "Henüz yeterli ölçüm yok", tema.SILIK, ""
    else:
        ad, p = max(var, key=lambda x: x[1])   # eşitlikte listedeki ilk
        if round(p) >= SINIR_ESIK:
            baslik = f"En uygun: {ad} ({p:.0f}/100)"
            renk = uygunluk_durumu(p)[1]
        else:
            baslik, renk = "Bu ağ hiçbir kullanım için uygun değil", tema.KOTU
        yetersiz = [a for a, q in var if round(q) < SINIR_ESIK]
        if yetersiz and round(p) >= SINIR_ESIK:
            alt = "Bu ağ " + ", ".join(_icin(a) for a in yetersiz) + " uygun değil"
        else:
            alt = ""

    f = QFrame()
    f.setObjectName("kart")
    f.setStyleSheet(KART_QSS)
    f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    lay = QVBoxLayout(f)
    lay.setContentsMargins(18, 12, 18, 14)
    lay.setSpacing(3)
    b = _etiket(baslik, 15, renk, QFont.Weight.DemiBold)
    b.setWordWrap(True)
    lay.addWidget(b)
    if alt:
        a = _etiket(alt, 12, tema.KOTU)
        a.setWordWrap(True)
        lay.addWidget(a)
    return f


class UygunlukGrafik(QWidget):
    """Ağın oyun, görüşme, video ve günlük kullanım için uygunluğunu gösterir."""

    SATIR = 64
    LEJANT = 28

    def __init__(self, o, parent=None):
        super().__init__(parent)
        self._o = o
        self.setMinimumHeight(self.SATIR * len(UYGUNLUK) + self.LEJANT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        x0, x1 = 170, max(320, w - 130)
        for i, (ad, ornek, olcutler, agirliklar) in enumerate(UYGUNLUK):
            y = i * self.SATIR
            puan = uygunluk_puani(self._o, olcutler, agirliklar)
            durum, renk = uygunluk_durumu(puan)

            # sol: ad ve örnek, çubukla aynı dikey ortada (y+26)
            p.setFont(font(13, QFont.Weight.DemiBold))
            p.setPen(tema.METIN)
            p.drawText(QRectF(0, y + 12, 160, 18), SOL, ad)
            p.setFont(font(11))
            p.setPen(tema.SILIK)
            p.drawText(QRectF(0, y + 31, 160, 16), SOL, ornek)

            # orta: çubuk, eşik çentikleri, sınırlayan ölçüt
            yol = QRectF(x0, y + 22, x1 - x0, 8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(yol, 4, 4)
            if puan is not None:
                p.setBrush(renk)
                p.drawRoundedRect(QRectF(x0, yol.top(), (x1 - x0) * puan / 100.0, 8), 4, 4)
            p.setPen(QPen(QColor(255, 255, 255, 110), 1.5))
            for esik in (SINIR_ESIK, UYGUN_ESIK):
                cx = x0 + (x1 - x0) * esik / 100.0
                p.drawLine(QPointF(cx, yol.top() - 3), QPointF(cx, yol.bottom() + 3))

            if puan is not None:
                sinir = sinirlayan_olcut(self._o, olcutler, agirliklar)
                if sinir:
                    p.setFont(font(11))
                    p.setPen(tema.SOLUK)
                    metin = p.fontMetrics().elidedText(
                        f"Sınırlayan: {sinir}", Qt.TextElideMode.ElideRight,
                        int(x1 - x0))
                    p.drawText(QRectF(x0, y + 37, x1 - x0, 16), SOL, metin)

            # sağ: puan ve durum
            p.setFont(font(12, QFont.Weight.DemiBold))
            p.setPen(renk)
            etiket = durum if puan is None else f"{puan:.0f} · {durum}"
            p.drawText(QRectF(x1 + 12, y + 17, w - x1 - 12, 18), SAG, etiket)

            p.setPen(QPen(QColor(255, 255, 255, 12), 1))
            p.drawLine(QPointF(0, y + self.SATIR - 0.5),
                       QPointF(w, y + self.SATIR - 0.5))

        # lejant
        ly = len(UYGUNLUK) * self.SATIR + 4
        p.setFont(font(11))
        x = x0
        for metin, renk in ((f"Uygun ({UYGUN_ESIK}+)", tema.IYI),
                            (f"Sınırda ({SINIR_ESIK}–{UYGUN_ESIK - 1})", tema.UYARI),
                            (f"Uygun değil (<{SINIR_ESIK})", tema.KOTU)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(renk)
            p.drawEllipse(QRectF(x, ly + 8, 8, 8))
            gen = p.fontMetrics().horizontalAdvance(metin)
            p.setPen(tema.SOLUK)
            p.drawText(QRectF(x + 14, ly, gen + 4, 24), SOL, metin)
            x += 14 + gen + 22
        p.end()


class TrendGrafik(QWidget):
    """Son 7 günün günlük puan trendi (0-10)."""

    UST, ALT, SOLM, SAGM = 16, 22, 26, 10

    def __init__(self, veri, parent=None):
        super().__init__(parent)
        self._veri = list(veri or [])
        self.setMinimumHeight(132)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w, h = self.width(), self.height()
        plot = QRectF(self.SOLM, self.UST,
                      w - self.SOLM - self.SAGM, h - self.UST - self.ALT)
        if len(self._veri) < 2:
            p.setFont(font(12))
            p.setPen(tema.SILIK)
            p.drawText(plot, Qt.AlignmentFlag.AlignCenter, "Yeterli veri yok")
            p.end()
            return

        for deger in (0, 5, 10):
            y = plot.bottom() - deger / 10.0 * plot.height()
            p.setPen(QPen(QColor(255, 255, 255, 22 if deger in (0, 10) else 12), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setFont(font(10))
            p.setPen(tema.SILIK)
            p.drawText(QRectF(0, y - 8, self.SOLM - 6, 16), SAG, str(deger))

        n = len(self._veri)
        son_puan = next((v for _, v in reversed(self._veri) if v is not None), None)
        if son_puan is None:
            p.setFont(font(12))
            p.setPen(tema.SILIK)
            p.drawText(plot, Qt.AlignmentFlag.AlignCenter, "Yeterli veri yok")
            p.end()
            return
        renk = tema.puan_rengi(son_puan)

        def nx(i):
            return plot.left() + (i / (n - 1)) * plot.width()

        def ny(v):
            return plot.bottom() - max(0.0, min(10.0, v)) / 10.0 * plot.height()

        noktalar = [None if v is None else QPointF(nx(i), ny(v))
                    for i, (_, v) in enumerate(self._veri)]

        # çizgi altı dolgu (kopuk günlerde parçalara ayrılır)
        parca = []
        for nk in noktalar + [None]:
            if nk is None:
                if len(parca) > 1:
                    dolgu = QPainterPath(parca[0])
                    for a, b in zip(parca, parca[1:]):
                        dolgu.lineTo(b)
                    dolgu.lineTo(parca[-1].x(), plot.bottom())
                    dolgu.lineTo(parca[0].x(), plot.bottom())
                    dolgu.closeSubpath()
                    p.fillPath(dolgu, alfali(renk, 26))
                parca = []
            else:
                parca.append(nk)

        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(renk, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                      Qt.PenJoinStyle.RoundJoin))
        parca = []
        for nk in noktalar + [None]:
            if nk is None:
                if len(parca) > 1:
                    p.drawPolyline(parca)
                parca = []
            else:
                parca.append(nk)

        for i, (_, v) in enumerate(self._veri):
            x = nx(i)
            p.setFont(font(9))
            p.setPen(tema.SILIK)
            p.drawText(QRectF(x - 24, plot.bottom() + 4, 48, 14), Qt.AlignmentFlag.AlignCenter,
                       time.strftime("%d.%m", time.localtime(self._veri[i][0])))
            if v is None:
                p.setPen(QPen(QColor(255, 255, 255, 40), 1))
                p.drawLine(QPointF(x - 2.5, plot.bottom() - 2.5),
                           QPointF(x + 2.5, plot.bottom() + 2.5))
                p.drawLine(QPointF(x + 2.5, plot.bottom() - 2.5),
                           QPointF(x - 2.5, plot.bottom() + 2.5))
                continue
            nokta = QPointF(x, ny(v))
            sonuncu = i == max(j for j, (_, d) in enumerate(self._veri) if d is not None)
            p.setPen(QPen(renk, 1.8))
            p.setBrush(tema.ZEMIN_ALT)
            p.drawEllipse(nokta, 4.2 if sonuncu else 3.2, 4.2 if sonuncu else 3.2)
            if sonuncu:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(alfali(renk, 60))
                p.drawEllipse(nokta, 8, 8)
                p.setBrush(renk)
                p.drawEllipse(nokta, 4.2, 4.2)
            p.setFont(font(9, QFont.Weight.DemiBold))
            p.setPen(tema.METIN)
            p.drawText(QRectF(x - 20, nokta.y() - 20, 40, 14),
                       Qt.AlignmentFlag.AlignCenter, tema.puan_metni(v))
        p.end()


class KopmaDagilimi(QWidget):
    """Kesinti sırasında sorunun yerel ağda mı, internette mi olduğunu gösterir."""

    def __init__(self, neden, n, gw_yanit, gw_yok, parent=None):
        super().__init__(parent)
        self._n = max(0, n)
        self._parcalar = self._hesapla(neden, max(0, gw_yanit), max(0, gw_yok))
        self.setMinimumHeight(30 + 18 * max(1, len(self._parcalar)))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _hesapla(self, neden, gw_yanit, gw_yok):
        if self._n <= 0:
            return []
        if neden == "wifi":
            return [(self._n, "Wi-Fi bağlantısı yok", tema.KOTU)]
        if neden == "bilinmiyor" or (not gw_yanit and not gw_yok):
            return [(self._n, "Kaynağı belirlenemedi", tema.SILIK)]
        parcalar = []
        if gw_yok:
            parcalar.append((gw_yok, "Yerel ağ · modem yanıt vermedi", tema.KOTU))
        if gw_yanit:
            parcalar.append((gw_yanit, "İnternet · modem yanıtlı, sunucular yanıtsız",
                             tema.UYARI))
        return parcalar

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        if not self._parcalar:
            p.setFont(font(12))
            p.setPen(tema.SILIK)
            p.drawText(QRectF(0, 0, w, self.height()),
                       Qt.AlignmentFlag.AlignCenter, "Kesinti sırasında ölçüm kaydı yok")
            p.end()
            return

        cubuk = QRectF(0, 6, w, 10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 12))
        p.drawRoundedRect(cubuk, 5, 5)
        yol = QPainterPath()
        yol.addRoundedRect(cubuk, 5, 5)
        p.save()
        p.setClipPath(yol)
        x = 0.0
        for adet, _, renk in self._parcalar:
            gen = w * adet / self._n
            p.setBrush(renk)
            p.drawRect(QRectF(x, cubuk.top(), gen, cubuk.height()))
            x += gen
        p.restore()

        y = 26
        for adet, ad, renk in self._parcalar:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(renk)
            p.drawEllipse(QPointF(4, y + 7), 3.5, 3.5)
            p.setFont(font(11))
            p.setPen(tema.SOLUK)
            p.drawText(QRectF(12, y, w - 12, 16), SOL,
                       f"{ad} · {adet} ölçüm (%{adet / self._n * 100:.0f})")
            y += 18
        p.end()


def _film_karti(o):
    """100 dakikalık bir filmi kesintiler yüzünden kaç dakikada bitireceğini tahmin eder."""
    ek = max(0.0, o.get("kopuk_yuzde") or 0.0)
    film = 100.0 + ek
    if o.get("izlenen_saat", 0) <= 0:
        deger, metin, alt, renk = "—", "Henüz yeterli ölçüm yok.", "", tema.SILIK
    elif ek < 0.05:
        deger, renk = "≈ 100 dk", tema.IYI
        metin = "100 dakikalık bir filmi kesintisiz tamamlarsın."
        alt = "Son 24 saatte kesinti görülmedi."
    else:
        renk = tema.IYI if ek < 0.5 else tema.UYARI if ek < 3 else tema.KOTU
        deger = f"≈ {film:.0f} dk"
        metin = ("100 dakikalık bir filmi olası kesintiler yüzünden yaklaşık "
                 f"{film:.0f} dakikada tamamlarsın.")
        alt = f"Kesinti oranı %{ek:.1f} · yaklaşık {ek:.0f} dk ek bekleme"

    f = QFrame()
    f.setObjectName("kart")
    f.setStyleSheet(KART_QSS)
    f.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    h = QHBoxLayout(f)
    h.setContentsMargins(18, 14, 18, 16)
    h.setSpacing(24)
    sol = QVBoxLayout()
    sol.setSpacing(2)
    sol.addWidget(_etiket("TAHMİNİ FİLM SÜRESİ (100 DK)", 10, tema.SOLUK,
                          QFont.Weight.DemiBold))
    sol.addWidget(_etiket(deger, 30, renk, QFont.Weight.Light))
    sol_kap = QWidget()
    sol_kap.setLayout(sol)
    sol_kap.setFixedWidth(230)
    h.addWidget(sol_kap)

    sag = QVBoxLayout()
    sag.setSpacing(3)
    m = _etiket(metin, 12, tema.METIN)
    m.setWordWrap(True)
    sag.addWidget(m)
    if alt:
        a = _etiket(alt, 11, tema.SILIK)
        a.setWordWrap(True)
        sag.addWidget(a)
    sag.addStretch()
    sag_kap = QWidget()
    sag_kap.setLayout(sag)
    h.addWidget(sag_kap, 1)
    return f


class KarsilastirmaListesi(QWidget):
    """Ağları puan, kesinti sayısı ve 7 günlük trendle karşılaştıran liste."""

    SATIR = 64

    def __init__(self, satirlar, secili=None, parent=None):
        super().__init__(parent)
        self._satirlar = list(satirlar or [])
        self._secili = secili
        self.setMinimumHeight(max(len(self._satirlar), 1) * self.SATIR)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        if not self._satirlar:
            p.setFont(font(13))
            p.setPen(tema.SOLUK)
            p.drawText(QRectF(0, 0, w, self.height()), Qt.AlignmentFlag.AlignCenter,
                       "Henüz ağ verisi yok")
            p.end()
            return
        for i, r in enumerate(self._satirlar):
            y = i * self.SATIR
            o = r["ozet"]
            renk = tema.puan_rengi(o["puan"])
            if r["ag"] == self._secili:
                p.setPen(QPen(QColor(255, 255, 255, 20), 1))
                p.setBrush(QColor(255, 255, 255, 10))
                p.drawRoundedRect(QRectF(0, y + 3, w, self.SATIR - 6), 10, 10)

            p.setFont(font(13, QFont.Weight.DemiBold))
            p.setPen(tema.METIN)
            p.drawText(QRectF(16, y + 10, w - 300, 18), SOL,
                       r["ag"] + ("  ·  bağlı" if r.get("aktif") else ""))
            p.setFont(font(11))
            p.setPen(tema.SOLUK)
            kopuk = tema.sure_metni(o["kopuk_saat"] * 3600) if o["kopuk_saat"] else "0"
            ort = "—" if o["ortalama_ping_ms"] is None else f'{o["ortalama_ping_ms"]:.0f} ms'
            p.drawText(QRectF(16, y + 30, w - 300, 16), SOL,
                       f"{o['kesinti_sayisi']} kesinti  ·  {kopuk} kopuk  ·  ort. {ort}")

            trend = r.get("trend") or []
            if trend:
                sparkline_ciz(p, QRectF(w - 286, y + 19, 132, 26), trend, renk)

            p.setFont(font(21, QFont.Weight.DemiBold))
            p.setPen(renk)
            p.drawText(QRectF(w - 130, y + 14, 84, 28), SAG, tema.puan_metni(o["puan"]))
            p.setFont(font(10))
            p.setPen(tema.SILIK)
            p.drawText(QRectF(w - 42, y + 21, 30, 18), SAG, "/10")
            if not o["puan_guvenilir"]:
                p.setFont(font(9))
                p.drawText(QRectF(w - 130, y + 42, 122, 14), SAG, "ön değerlendirme")

            if i < len(self._satirlar) - 1:
                p.setPen(QPen(QColor(255, 255, 255, 12), 1))
                p.drawLine(QPointF(16, y + self.SATIR - 0.5),
                           QPointF(w - 8, y + self.SATIR - 0.5))
        p.end()


class KarsilastirmaPenceresi(QDialog):
    """Tüm ağların puanlarını ve 7 günlük trendlerini yan yana gösterir."""

    def __init__(self, secili, depo, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pinger · Ağ karşılaştırması")
        self.setStyleSheet(PENCERE_QSS)
        self.setMinimumSize(640, 400)
        self.resize(700, 470)

        k = QVBoxLayout(self)
        k.setContentsMargins(24, 22, 24, 20)
        k.setSpacing(6)
        baslik = QLabel("Ağ karşılaştırması")
        baslik.setObjectName("baslik")
        k.addWidget(baslik)
        alt = QLabel("Son 7 günün günlük puan trendi  ·  sağdaki puan son 24 saat")
        alt.setObjectName("alt")
        k.addWidget(alt)
        k.addSpacing(10)

        acik = depo.acik_kesinti_bilgisi()
        trendler = depo.ag_trendleri()
        satirlar = []
        for ssid, a in depo.ag_sayaclari().items():
            ac = acik[1] if acik and acik[0] == ssid else 0
            satirlar.append({"ag": ssid, "ozet": ag.ozet(a, ac),
                             "aktif": ssid == depo.simdiki_ag,
                             "trend": trendler.get(ssid, [])})
        satirlar.sort(key=lambda r: -r["ozet"]["puan"])

        alan = QScrollArea()
        alan.setWidgetResizable(True)
        alan.setFrameShape(QScrollArea.Shape.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        alan.setStyleSheet(KAYDIRMA_QSS)
        alan.viewport().setAutoFillBackground(False)
        alan.viewport().setStyleSheet("background: transparent;")
        alan.setWidget(KarsilastirmaListesi(satirlar, secili))
        k.addWidget(alan, 1)

        satir = QHBoxLayout()
        satir.addStretch()
        kapat = QPushButton("Kapat")
        kapat.clicked.connect(self.accept)
        satir.addWidget(kapat)
        k.addLayout(satir)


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
        self.ust = ust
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

    # ---------------------------------------------------------- dışa aktarma
    def _disa_aktar_kur(self, tur, nesne, depo):
        self._aktar_tur, self._aktar_nesne, self._aktar_depo = tur, nesne, depo
        self.aktar = QToolButton()
        self.aktar.setText("Dışa aktar  ▾")
        self.aktar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.aktar.setStyleSheet(AKTAR_QSS)
        self.aktar.setToolTip("Bu kaydı CSV, JSON veya HTML olarak kaydet")
        self.aktar.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.aktar)
        for bicim, ad in rapor.BICIMLER.items():
            eylem = menu.addAction(f"{ad} olarak kaydet")
            eylem.triggered.connect(lambda _=False, b=bicim: self._aktar(b))
        self.aktar.setMenu(menu)
        self.ust.addWidget(self.aktar)

    def _aktar(self, bicim):
        try:
            ad, icerik = rapor.disa_aktar(self._aktar_tur, self._aktar_nesne,
                                          self._aktar_depo, bicim)
        except Exception as hata:  # beklenmeyen veri durumunda kullanıcıyı bilgilendir
            QMessageBox.warning(self, "Dışa aktarılamadı", str(hata))
            return
        klasor = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation) or ""
        yol, _ = QFileDialog.getSaveFileName(
            self, "Dışa aktar", os.path.join(klasor, ad),
            f"{rapor.BICIMLER[bicim]} (*.{bicim})")
        if not yol:
            return
        try:
            with open(yol, "w", encoding="utf-8", newline="") as f:
                f.write(icerik)
        except OSError as hata:
            QMessageBox.warning(self, "Kaydedilemedi", str(hata))
            return

        kutu = QMessageBox(self)
        kutu.setWindowTitle("Dışa aktarıldı")
        kutu.setText(f"{os.path.basename(yol)} kaydedildi.")
        kutu.setInformativeText(yol)
        ac = kutu.addButton("Dosyayı aç", QMessageBox.ButtonRole.AcceptRole)
        kutu.addButton(QMessageBox.StandardButton.Ok)
        kutu.exec()
        if kutu.clickedButton() is ac:
            QDesktopServices.openUrl(QUrl.fromLocalFile(yol))


class AgDetayi(_Detay):
    """Bir Wi-Fi ağının puanı, ölçümleri ve kesinti geçmişi."""

    kesinti_secildi = Signal(object)

    def __init__(self, ssid, depo, parent=None):
        super().__init__(parent)
        self.ssid = ssid
        self._depo = depo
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
        self._disa_aktar_kur("ag", ssid, depo)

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
        puan_et = _etiket(tema.puan_metni(o["puan"]), 52, renk, QFont.Weight.Light)
        puan_satir.addWidget(puan_et)
        on = _etiket("/10", 15, tema.SOLUK)
        on.setContentsMargins(0, 0, 0, 10)
        puan_satir.addWidget(on, 0, Qt.AlignmentFlag.AlignBottom)
        puan_satir.addStretch()
        sol.addLayout(puan_satir)
        sol.addWidget(_etiket("AĞ PUANI", 10, tema.SOLUK, QFont.Weight.DemiBold))
        if o["puan_guvenilir"]:
            sol.addWidget(_etiket("Son 24 saat değerlendirildi", 11, tema.SILIK))
        else:
            sol.addWidget(_etiket("Ön değerlendirme · 2 saatten az izlendi",
                                  11, tema.UYARI))
        sol.addWidget(_etiket("Bugünkü deneyimin (0-10)", 11, tema.SOLUK))
        secim = QComboBox()
        secim.addItems(["Puan verme"] + [str(i) for i in range(11)])
        verilen = depo.deneyim_oku(ssid)
        secim.setCurrentIndex(0 if verilen is None else int(verilen) + 1)

        def deneyim_degisti(i):
            depo.deneyim_kaydet(ssid, None if i == 0 else i - 1)
            yeni = ag.ozet(depo.ag_sayaclari()[ssid], acik_sn)["puan"]
            puan_et.setText(tema.puan_metni(yeni))
            puan_et.setStyleSheet(f"color: {tema.puan_rengi(yeni).name()};")

        secim.currentIndexChanged.connect(deneyim_degisti)
        sol.addWidget(secim)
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
                            PuanDagilimi(o["puan_kirilimi"])), 1)
        alt_metin = "\n".join(
            f"{ad}:  {'—' if o[k] is None else tema.puan_metni(o[k])}"
            for ad, k in (("Yerel / Wi-Fi", "yerel_puani"), ("İnternet (ISP)", "isp_puani"),
                          ("Akşam 17-23", "aksam_puani"), ("Gece 00-12", "gece_puani"),
                          ("Ölçüm puanı", "olcum_puani")))
        sag.addLayout(bolum("AYRI PUANLAR", tema.SOLUK,
                            _etiket(alt_metin, 12, tema.METIN)), 1)
        sag_kap = QWidget()
        sag_kap.setLayout(sag)
        sh.addWidget(sag_kap, 1)
        self.govde.addWidget(skor)

        # puan trendi
        trend_bas = QHBoxLayout()
        trend_bas.setContentsMargins(2, 6, 0, 0)
        trend_bas.addWidget(_etiket("Puan trendi (son 7 gün)", 13, tema.METIN,
                                    QFont.Weight.DemiBold))
        trend_bas.addStretch()
        kars = MetinDugme("Ağları karşılaştır  →")
        kars.tiklandi.connect(self._karsilastir)
        trend_bas.addWidget(kars)
        self.govde.addLayout(trend_bas)
        trend = depo.ag_trendleri().get(ssid, [])
        self.govde.addWidget(TrendGrafik(trend))
        trend_not = _etiket(
            "Her nokta o günün ortalama puanıdır; × işareti ölçüm olmayan günü "
            "gösterir. Puan son 24 saati değerlendirir.", 11, tema.SILIK)
        trend_not.setWordWrap(True)
        self.govde.addWidget(trend_not)

        # kullanım uygunluğu
        self._ara_baslik("Bu ağ ne için uygun?")
        self.govde.addWidget(_uygunluk_ozeti(o))
        self.govde.addWidget(UygunlukGrafik(o))
        uygunluk_not = _etiket(
            "Değerlendirme ortalama gecikme, jitter, paket kaybı ve kesinti "
            "süresine dayanır; indirme/hız (bant genişliği) ölçülmez.", 11, tema.SILIK)
        uygunluk_not.setWordWrap(True)
        self.govde.addWidget(uygunluk_not)
        self.govde.addWidget(_film_karti(o))

        # ölçüm kartları
        def sure(sn):
            return tema.sure_metni(sn) if sn and sn > 0 else "Yok"

        kayip = o["paket_kaybi_yuzde"]
        kartlar = [
            _kart("Medyan gecikme", _ms(o["medyan_ping_ms"]),
                  "" if o["medyan_ping_ms"] is None else "ms"),
            _kart("p95 gecikme", _ms(o["p95_ping_ms"]),
                  "" if o["p95_ping_ms"] is None else "ms"),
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
            "Ölçüm puanı kesinti, paket kaybı, medyan ve p95 gecikme ile jitter'ın "
            "ağırlıklı geometrik ortalamasıdır. Verdiğin günlük deneyim puanı sonucu "
            "%30 etkiler.", 11, tema.SILIK)
        not_metni.setWordWrap(True)
        self.govde.addWidget(not_metni)
        self.govde.addStretch()

    def _karsilastir(self):
        KarsilastirmaPenceresi(self.ssid, self._depo, self.window()).exec()


class KesintiDetayi(_Detay):
    """Tek bir kesintinin zamanı, süresi, nedeni ve ölçüm bağlamı."""

    ag_secildi = Signal(str)
    grafik_istendi = Signal(object)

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
        self._disa_aktar_kur("kesinti", self._k, depo)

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

        # kesinti çevresindeki gecikme grafiği
        grafik_bas = QHBoxLayout()
        grafik_bas.setContentsMargins(2, 6, 0, 0)
        grafik_bas.addWidget(_etiket("Kesinti çevresindeki gecikme", 13, tema.METIN,
                                     QFont.Weight.DemiBold))
        grafik_bas.addStretch()
        grafik_link = MetinDugme("Ana grafikte göster  →")
        grafik_link.tiklandi.connect(lambda: self.grafik_istendi.emit(self._k))
        grafik_bas.addWidget(grafik_link)
        self.govde.addLayout(grafik_bas)

        self.grafik = Grafik()
        self.grafik.setFixedHeight(180)
        self.grafik.nabiz = False
        self.govde.addWidget(self.grafik)
        self._mini_veri(depo)
        grafik_not = _etiket(
            "Kırmızı bant kesintinin sürdüğü aralığı gösterir; çevresindeki "
            "ölçümler gecikmenin nasıl değiştiğini anlatır.", 11, tema.SILIK)
        grafik_not.setWordWrap(True)
        self.govde.addWidget(grafik_not)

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

        # kesinti kaynak çizelgesi (nerede koptu?)
        kaynak_bas = QHBoxLayout()
        kaynak_bas.setContentsMargins(2, 8, 0, 2)
        kaynak_bas.addWidget(_etiket("KESINTİ KAYNAĞI (NERDE KOPTU?)", 11,
                                     tema.SOLUK, QFont.Weight.DemiBold))
        kaynak_bas.addStretch()
        self.govde.addLayout(kaynak_bas)
        self.govde.addWidget(
            KopmaDagilimi(neden, bag["olcum"], bag["gw_yanit"], bag["gw_yok"]))

        # kullanıcı notu
        self._depo = depo
        not_kutu = QFrame()
        not_kutu.setObjectName("kart")
        not_kutu.setStyleSheet(KART_QSS)
        nv = QVBoxLayout(not_kutu)
        nv.setContentsMargins(18, 14, 18, 16)
        nv.setSpacing(6)
        nv.addWidget(_etiket("NOT", 10, tema.SOLUK, QFont.Weight.DemiBold))
        not_satir = QHBoxLayout()
        not_satir.setSpacing(8)
        self.not_giris = QLineEdit()
        self.not_giris.setStyleSheet(NOT_QSS)
        self.not_giris.setPlaceholderText("Örn. ISS kaynaklı, modem yeniden başlatıldı")
        self.not_giris.setText(self._k.get("not") or "")
        self.not_giris.setClearButtonEnabled(True)
        self.not_giris.returnPressed.connect(self._not_kaydet)
        not_satir.addWidget(self.not_giris, 1)
        self.not_dugme = QToolButton()
        self.not_dugme.setText("Notu kaydet")
        self.not_dugme.setStyleSheet(AKTAR_QSS)
        self.not_dugme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.not_dugme.clicked.connect(self._not_kaydet)
        not_satir.addWidget(self.not_dugme)
        nv.addLayout(not_satir)
        self.not_durum = _etiket("", 11, tema.IYI)
        nv.addWidget(self.not_durum)
        self.govde.addWidget(not_kutu)

        if ag_adi:
            baglanti = QHBoxLayout()
            link = MetinDugme("Ağ ayrıntısını aç  →")
            link.tiklandi.connect(lambda: self.ag_secildi.emit(ag_adi))
            baglanti.addWidget(link)
            baglanti.addStretch()
            self.govde.addLayout(baglanti)

        self.govde.addStretch()

    def _not_kaydet(self):
        kid = self._k.get("id")
        if kid is None:
            return
        metin = self.not_giris.text().strip()
        self._depo.not_ekle(kid, metin)
        self._k["not"] = metin
        self.not_durum.setText("Not kaydedildi." if metin else "Not silindi.")

    def _mini_veri(self, depo):
        """Kesintinin çevresini (± birkaç dk) gösteren grafik verisini yükler."""
        bit = int(self._bit)
        sure = max(30, bit - self._bas)
        pay = max(90, min(1800, sure))
        t0, t1 = self._bas - pay, bit + pay
        sn = max(1, t1 - t0)
        kova = max(3, int(sn / 120))
        self.grafik.veri_ata(sn, kova, depo.kovalar(sn, kova, t1),
                             [(self._bas, bit)], t1)

    def tik(self):
        if self._suruyor:
            self._sure_et.setText(tema.sure_metni(time.time() - self._bas))
