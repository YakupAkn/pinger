"""Pinger - renkler, yazı tipleri ve biçimlendirme yardımcıları."""
from datetime import datetime

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap)

ZEMIN_UST = QColor("#151A24")
ZEMIN_ALT = QColor("#0B0E13")
KENAR = QColor(255, 255, 255, 24)
METIN = QColor("#F3F6FA")
SOLUK = QColor("#8B95A7")
SILIK = QColor("#566072")
VURGU = QColor("#5AB4E6")
IYI = QColor("#34D399")
UYARI = QColor("#FBBF24")
KOTU = QColor("#F87171")
GRI = QColor("#6B7482")

ESIK_YAVAS = 120  # ms

DURUM_RENK = {
    "iyi": IYI, "yavas": UYARI, "kararsiz": UYARI,
    "kesinti": KOTU, "yerel": KOTU, "wifi": KOTU, "duraklatildi": GRI, "olculuyor": GRI,
}
DURUM_BASLIK = {
    "iyi": "Bağlantı iyi", "yavas": "Bağlantı yavaş", "kararsiz": "Kararsız",
    "kesinti": "İnternet yok", "yerel": "Yerel ağ sorunu", "wifi": "Wi-Fi bağlantısı koptu",
    "duraklatildi": "Duraklatıldı", "olculuyor": "Ölçülüyor",
}
NEDEN_ETIKET = {
    "internet": "İnternet bağlantısı koptu",
    "wifi": "Wi-Fi bağlantısı koptu (ağa bağlı değil)",
    "yerel": "Yerel ağ kesildi (modem veya Wi-Fi)",
    "bilinmiyor": "Bağlantı koptu",
}

AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz",
         "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def alfali(renk, alfa):
    c = QColor(renk)
    c.setAlpha(int(max(0, min(255, alfa))))
    return c


def puan_rengi(p):
    return IYI if p >= 8 else UYARI if p >= 5 else KOTU


def puan_metni(p):
    return f"{p:.1f}".replace(".0", "") if p < 10 else "10"


def ms_rengi(ms):
    if ms is None:
        return KOTU
    return IYI if ms < ESIK_YAVAS else UYARI


def font(piksel, agirlik=QFont.Weight.Normal, aralik=0.0):
    f = QFont()
    f.setFamilies(["Segoe UI Variable Display", "Segoe UI Variable Text",
                   "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans",
                   "Arial"])
    f.setPixelSize(int(piksel))
    f.setWeight(agirlik)
    if aralik:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, aralik)
    return f


# ---------------------------------------------------------------- biçimlendirme
def sure_metni(sn):
    sn = int(round(sn))
    if sn < 60:
        return f"{sn} sn"
    dk = sn // 60
    if dk < 60:
        kalan = sn % 60
        return f"{dk} dk {kalan} sn" if dk < 3 and kalan else f"{dk} dk"
    sa, dk = divmod(dk, 60)
    if sa < 24:
        return f"{sa} sa {dk} dk" if dk else f"{sa} sa"
    g, sa = divmod(sa, 24)
    return f"{g} g {sa} sa" if sa else f"{g} g"


def saat_metni(ts, saniyeli=False):
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S" if saniyeli else "%H:%M")


def zaman_metni(ts):
    d = datetime.fromtimestamp(ts)
    fark = (datetime.now().date() - d.date()).days
    saat = d.strftime("%H:%M")
    if fark == 0:
        return f"Bugün {saat}"
    if fark == 1:
        return f"Dün {saat}"
    return f"{d.day} {AYLAR[d.month - 1]} {saat}"


# ---------------------------------------------------------------- logo
_NABIZ = [(0.17, 0.55), (0.33, 0.55), (0.41, 0.38), (0.51, 0.70),
          (0.61, 0.32), (0.69, 0.55), (0.83, 0.55)]


def logo_ciz(p, r):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#202A38"))
    g.setColorAt(1, QColor("#0D1218"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(r, r.width() * 0.22, r.width() * 0.22)

    yol = QPainterPath()
    for i, (x, y) in enumerate(_NABIZ):
        nokta = (r.left() + x * r.width(), r.top() + y * r.height())
        if i == 0:
            yol.moveTo(*nokta)
        else:
            yol.lineTo(*nokta)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for genislik, renk in ((0.13, alfali(VURGU, 22)), (0.07, VURGU)):
        kalem = QPen(renk, r.width() * genislik, Qt.PenStyle.SolidLine,
                     Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(kalem)
        p.drawPath(yol)


def logo_pixmap(boyut, dpr=1.0):
    px = QPixmap(int(boyut * dpr), int(boyut * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    logo_ciz(p, QRectF(0, 0, boyut, boyut))
    p.end()
    return px
