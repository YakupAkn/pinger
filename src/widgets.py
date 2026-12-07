"""Pinger - özel çizimli arayüz bileşenleri."""
import math
import time

from PySide6.QtCore import (QEasingCurve, QPointF, QRectF, QSize, Qt,
                            QVariantAnimation, Signal)
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QSizePolicy, QWidget

import tema
from tema import alfali, font

AA = QPainter.RenderHint.Antialiasing
SIFIR_KALEM = Qt.PenStyle.NoPen
SIFIR_FIRCA = Qt.BrushStyle.NoBrush
SAG = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
SOL = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
ORTA = Qt.AlignmentFlag.AlignCenter


def sparkline_ciz(p, kutu, veri, renk):
    """[(zaman, puan)] listesini 0-10 ölçeğinde küçük bir çizgi olarak çizer."""
    if not veri or len(veri) < 2:
        return
    p.save()
    p.setPen(SIFIR_KALEM)
    p.setBrush(QColor(255, 255, 255, 10))
    p.drawRoundedRect(kutu, 3, 3)
    p.setPen(QPen(QColor(255, 255, 255, 16), 1, Qt.PenStyle.DashLine))
    orta = kutu.bottom() - kutu.height() / 2
    p.drawLine(QPointF(kutu.left() + 2, orta), QPointF(kutu.right() - 2, orta))

    n = len(veri)
    noktalar = []
    for i, (_, deger) in enumerate(veri):
        if deger is None:
            noktalar.append(None)
            continue
        x = kutu.left() + (i / (n - 1)) * kutu.width()
        y = kutu.bottom() - max(0.0, min(10.0, deger)) / 10.0 * kutu.height()
        noktalar.append(QPointF(x, y))

    p.setBrush(SIFIR_FIRCA)
    p.setPen(QPen(renk, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    parca = []
    for nk in noktalar + [None]:
        if nk is None:
            if len(parca) > 1:
                p.drawPolyline(parca)
            elif len(parca) == 1:
                p.setPen(SIFIR_KALEM)
                p.setBrush(renk)
                p.drawEllipse(parca[0], 1.8, 1.8)
            parca = []
        else:
            parca.append(nk)

    son = next((nk for nk in reversed(noktalar) if nk is not None), None)
    if son is not None:
        p.setPen(SIFIR_KALEM)
        p.setBrush(alfali(renk, 55))
        p.drawEllipse(son, 4.2, 4.2)
        p.setBrush(renk)
        p.drawEllipse(son, 2.3, 2.3)
    p.restore()


# =============================================================== küçük parçalar
class Logo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(22, 22)

    def paintEvent(self, e):
        p = QPainter(self)
        tema.logo_ciz(p, QRectF(0, 0, 22, 22))


class KapatDugme(QWidget):
    tiklandi = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._ustte = False

    def enterEvent(self, e):
        self._ustte = True
        self.update()

    def leaveEvent(self, e):
        self._ustte = False
        self.update()

    def mousePressEvent(self, e):
        # Olayı burada kabul et; yoksa pencereye yükselir ve sürükleme başlatıp tıklamayı yutar
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.tiklandi.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        if self._ustte:
            p.setPen(SIFIR_KALEM)
            p.setBrush(alfali(tema.KOTU, 40))
            p.drawRoundedRect(QRectF(self.rect()), 9, 9)
        p.setPen(QPen(tema.METIN if self._ustte else tema.SOLUK, 1.6,
                      Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        c = self.rect().center()
        d = 5
        p.drawLine(QPointF(c.x() - d, c.y() - d), QPointF(c.x() + d, c.y() + d))
        p.drawLine(QPointF(c.x() + d, c.y() - d), QPointF(c.x() - d, c.y() + d))


class MetinDugme(QWidget):
    tiklandi = Signal()

    def __init__(self, metin, parent=None):
        super().__init__(parent)
        self._metin = metin
        self._ustte = False
        self._font = font(12, QFont.Weight.DemiBold)
        w = QFontMetrics(self._font).horizontalAdvance(metin) + 4
        self.setFixedSize(w, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, e):
        self._ustte = True
        self.update()

    def leaveEvent(self, e):
        self._ustte = False
        self.update()

    def mousePressEvent(self, e):
        # Olayı burada kabul et; yoksa pencereye yükselir ve sürükleme başlatıp tıklamayı yutar
        e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.tiklandi.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        f = QFont(self._font)
        f.setUnderline(self._ustte)
        p.setFont(f)
        p.setPen(tema.METIN if self._ustte else tema.VURGU)
        p.drawText(QRectF(self.rect()), SOL, self._metin)


class Rozet(QWidget):
    """Parıldayan durum noktası."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(24, 24)
        self._renk = QColor(tema.GRI)
        self._hedef = QColor(tema.GRI)
        self._nabiz = False
        self._faz = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(400)
        self._anim.valueChanged.connect(self._adim)

    def ata(self, renk, nabiz):
        self._nabiz = nabiz
        if QColor(renk) != self._hedef:
            self._hedef = QColor(renk)
            self._anim.stop()
            self._anim.setStartValue(QColor(self._renk))
            self._anim.setEndValue(QColor(renk))
            self._anim.start()
        self.update()

    def faz_ata(self, faz):
        self._faz = faz
        if self._nabiz:
            self.update()

    def _adim(self, v):
        self._renk = QColor(v)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        c = QPointF(12, 12)
        g = QRadialGradient(c, 12)
        g.setColorAt(0, alfali(self._renk, 40))
        g.setColorAt(1, alfali(self._renk, 0))
        p.setPen(SIFIR_KALEM)
        p.setBrush(g)
        p.drawEllipse(c, 12, 12)
        if self._nabiz:
            r = 5 + 6.5 * self._faz
            p.setPen(QPen(alfali(self._renk, 85 * (1 - self._faz)), 1.2))
            p.setBrush(SIFIR_FIRCA)
            p.drawEllipse(c, r, r)
        p.setPen(SIFIR_KALEM)
        p.setBrush(self._renk)
        p.drawEllipse(c, 5, 5)


class Segment(QWidget):
    """Kayan vurgulu, üç seçenekli zaman aralığı seçici."""
    secildi = Signal(int)
    GEN = 62

    def __init__(self, etiketler, secili=0, parent=None, gen=None):
        super().__init__(parent)
        if gen:
            self.GEN = gen
        self._et = list(etiketler)
        self._secili = secili
        self._konum = float(secili)
        self.setFixedSize(self.GEN * len(self._et) + 8, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._adim)

    @property
    def secili(self):
        return self._secili

    def _adim(self, v):
        self._konum = float(v)
        self.update()

    def mousePressEvent(self, e):
        i = int((e.position().x() - 4) // self.GEN)
        i = max(0, min(i, len(self._et) - 1))
        self.sec(i)

    def sec(self, i, yay=True):
        """Bir seçeneği programatik olarak seçer."""
        i = max(0, min(int(i), len(self._et) - 1))
        if i == self._secili:
            return
        self._secili = i
        self._anim.stop()
        self._anim.setStartValue(self._konum)
        self._anim.setEndValue(float(i))
        self._anim.start()
        if yay:
            self.secildi.emit(i)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawRoundedRect(r, 10, 10)
        h = QRectF(4 + self._konum * self.GEN, 4, self.GEN, self.height() - 8)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(h, 7, 7)
        for i, t in enumerate(self._et):
            aktif = abs(i - self._konum) < 0.5
            p.setFont(font(12, QFont.Weight.DemiBold if aktif else QFont.Weight.Normal))
            p.setPen(tema.METIN if aktif else tema.SOLUK)
            p.drawText(QRectF(4 + i * self.GEN, 0, self.GEN, self.height()), ORTA, t)


class HedefListesi(QWidget):
    """Ağ geçidi + üç sunucunun anlık gecikmesi."""
    SATIR = 27

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(250, self.SATIR * 4)
        self._satirlar = []

    def ata(self, satirlar):
        self._satirlar = satirlar
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        for i, (ad, ms, durum) in enumerate(self._satirlar):
            y = i * self.SATIR
            cy = y + self.SATIR / 2
            soluk = durum in ("bilinmiyor", "pasif")
            renk = tema.SILIK if soluk else tema.ms_rengi(ms)
            p.setPen(SIFIR_KALEM)
            p.setBrush(alfali(renk, 60))
            p.drawEllipse(QPointF(7, cy), 6, 6)
            p.setBrush(renk)
            p.drawEllipse(QPointF(7, cy), 3.2, 3.2)
            p.setFont(font(13))
            p.setPen(tema.SOLUK)
            p.drawText(QRectF(24, y, 130, self.SATIR), SOL, ad)
            if ms is None or soluk:
                metin, kr = "—", tema.SILIK
            else:
                metin, kr = f"{ms:.0f} ms", tema.METIN
            p.setFont(font(13, QFont.Weight.DemiBold))
            p.setPen(kr)
            p.drawText(QRectF(130, y, self.width() - 134, self.SATIR), SAG, metin)
            if i < len(self._satirlar) - 1:
                p.setPen(QPen(QColor(255, 255, 255, 12), 1))
                p.drawLine(QPointF(0, y + self.SATIR - 0.5),
                           QPointF(self.width(), y + self.SATIR - 0.5))


class Kart(QWidget):
    def __init__(self, baslik, parent=None):
        super().__init__(parent)
        self.setFixedHeight(82)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._baslik = baslik
        self._deger, self._birim, self._renk, self._aralik = "—", "", tema.METIN, ""

    def ata(self, deger, birim="", renk=None):
        self._deger, self._birim = deger, birim
        self._renk = renk or tema.METIN
        self.update()

    def aralik_ata(self, metin):
        self._aralik = metin
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(255, 255, 255, 16), 1))
        p.setBrush(QColor(255, 255, 255, 9))
        p.drawRoundedRect(r, 14, 14)
        p.setFont(font(10, QFont.Weight.DemiBold, 0.9))
        p.setPen(tema.SOLUK)
        p.drawText(QRectF(16, 12, r.width() - 32, 16), SOL, self._baslik)
        p.setFont(font(11))
        p.setPen(tema.SILIK)
        p.drawText(QRectF(16, 12, r.width() - 32, 16), SAG, self._aralik)
        f = font(28, QFont.Weight.Light)
        p.setFont(f)
        p.setPen(self._renk)
        taban = QPointF(16, 64)
        p.drawText(taban, self._deger)
        if self._birim:
            gen = QFontMetrics(f).horizontalAdvance(self._deger)
            p.setFont(font(13))
            p.setPen(tema.SOLUK)
            p.drawText(QPointF(16 + gen + 5, 64), self._birim)


class KesintiListesi(QWidget):
    SATIR = 46
    secildi = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._veri = []
        self._ustte = -1
        self._bos_metin = ("Kayıtlı kesinti yok",
                           "Pinger arka planda izlemeye devam ediyor.")
        self.setMouseTracking(True)
        self.setToolTip("Ayrıntı için bir kesintiye tıklayın")
        self.setMinimumHeight(self.SATIR)

    def bos_ata(self, baslik, alt):
        self._bos_metin = (baslik, alt)

    def ata(self, veri):
        self._veri = veri
        if self._ustte >= len(veri):
            self._ustte = -1
        self.setMinimumHeight(max(len(veri), 1) * self.SATIR)
        self.update()

    def _sira(self, y):
        i = int(y // self.SATIR)
        return i if 0 <= i < len(self._veri) else -1

    def mouseMoveEvent(self, e):
        i = self._sira(e.position().y())
        if i != self._ustte:
            self._ustte = i
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0
                           else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e):
        if self._ustte != -1:
            self._ustte = -1
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            i = self._sira(e.position().y())
            if i >= 0:
                self.secildi.emit(self._veri[i])

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        if not self._veri:
            self._bos(p, w)
            return
        simdi = int(time.time())
        for i, k in enumerate(self._veri):
            y = i * self.SATIR
            suruyor = k["bit"] is None
            bit = simdi if suruyor else k["bit"]
            renk = tema.UYARI if k["neden"] == "yerel" else tema.KOTU  # wifi = kırmızı

            if i == self._ustte:
                p.setPen(SIFIR_KALEM)
                p.setBrush(QColor(255, 255, 255, 12))
                p.drawRoundedRect(QRectF(0, y + 3, w, self.SATIR - 4), 8, 8)

            p.setPen(SIFIR_KALEM)
            p.setBrush(renk)
            p.drawRoundedRect(QRectF(2, y + 11, 3.5, self.SATIR - 22), 1.7, 1.7)

            if suruyor:
                bitis = "şimdi"
            elif time.localtime(k["bas"])[:3] == time.localtime(bit)[:3]:
                bitis = tema.saat_metni(bit)
            else:
                bitis = tema.zaman_metni(bit)
            p.setFont(font(13, QFont.Weight.DemiBold))
            p.setPen(tema.METIN)
            p.drawText(QRectF(18, y + 6, w - 140, 18), SOL,
                       f"{tema.zaman_metni(k['bas'])}  →  {bitis}")
            p.setFont(font(12))
            p.setPen(tema.SOLUK)
            neden = tema.NEDEN_ETIKET.get(k["neden"], "Bağlantı koptu")
            if k.get("ag"):
                neden += f"  ·  {k['ag']}"
            notu = (k.get("not") or "").strip()
            if notu:
                neden += "  ·  " + (notu if len(notu) <= 60 else notu[:57] + "…")
            p.drawText(QRectF(18, y + 24, w - 140, 16), SOL, neden)

            p.setFont(font(15, QFont.Weight.DemiBold))
            p.setPen(renk if suruyor else tema.METIN)
            p.drawText(QRectF(w - 160, y + 5, 154, 20), SAG,
                       tema.sure_metni(bit - k["bas"]))
            if suruyor:
                p.setFont(font(11))
                p.setPen(renk)
                p.drawText(QRectF(w - 160, y + 25, 154, 16), SAG, "sürüyor")

            if i < len(self._veri) - 1:
                p.setPen(QPen(QColor(255, 255, 255, 12), 1))
                p.drawLine(QPointF(18, y + self.SATIR - 0.5),
                           QPointF(w - 6, y + self.SATIR - 0.5))

    def _bos(self, p, w):
        cx, cy = w / 2, self.height() / 2 - 20
        p.setPen(SIFIR_KALEM)
        p.setBrush(alfali(tema.IYI, 34))
        p.drawEllipse(QPointF(cx, cy), 15, 15)
        p.setPen(QPen(tema.IYI, 2.1, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        yol = QPainterPath()
        yol.moveTo(cx - 5.5, cy + 0.5)
        yol.lineTo(cx - 1.5, cy + 4.5)
        yol.lineTo(cx + 6, cy - 4)
        p.setBrush(SIFIR_FIRCA)
        p.drawPath(yol)
        p.setFont(font(14, QFont.Weight.DemiBold))
        p.setPen(tema.METIN)
        p.drawText(QRectF(0, cy + 22, w, 20), ORTA, self._bos_metin[0])
        p.setFont(font(12))
        p.setPen(tema.SOLUK)
        p.drawText(QRectF(0, cy + 42, w, 18), ORTA, self._bos_metin[1])


class AgListesi(QWidget):
    """Ağ başına özet: ad, ortalama ping / jitter / kopuk süre ve 10 üzerinden puan."""
    SATIR = 46
    secildi = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._veri = []
        self._ustte = -1
        self._bos_metin = "Henüz ağ verisi yok"
        self.setMouseTracking(True)
        self.setToolTip("Ayrıntı için bir ağa tıklayın")
        self.setMinimumHeight(self.SATIR)

    def bos_ata(self, metin):
        self._bos_metin = metin

    def ata(self, veri):
        self._veri = veri
        if self._ustte >= len(veri):
            self._ustte = -1
        self.setMinimumHeight(max(len(veri), 1) * self.SATIR)
        self.update()

    def _sira(self, y):
        i = int(y // self.SATIR)
        return i if 0 <= i < len(self._veri) else -1

    def mouseMoveEvent(self, e):
        i = self._sira(e.position().y())
        if i != self._ustte:
            self._ustte = i
            self.setCursor(Qt.CursorShape.PointingHandCursor if i >= 0
                           else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, e):
        if self._ustte != -1:
            self._ustte = -1
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            i = self._sira(e.position().y())
            if i >= 0:
                self.secildi.emit(self._veri[i])

    @staticmethod
    def _ms(v):
        return "—" if v is None else (f"{v:.1f}" if v < 10 else f"{v:.0f}") + " ms"

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(AA)
        w = self.width()
        if not self._veri:
            p.setFont(font(13))
            p.setPen(tema.SOLUK)
            p.drawText(QRectF(0, 0, w, self.height()), ORTA, self._bos_metin)
            return
        for i, r in enumerate(self._veri):
            y = i * self.SATIR
            o = r["ozet"]
            renk = tema.puan_rengi(o["puan"])

            if i == self._ustte:
                p.setPen(SIFIR_KALEM)
                p.setBrush(QColor(255, 255, 255, 12))
                p.drawRoundedRect(QRectF(0, y + 3, w, self.SATIR - 4), 8, 8)

            p.setPen(SIFIR_KALEM)
            p.setBrush(renk if r["aktif"] else alfali(renk, 90))
            p.drawRoundedRect(QRectF(2, y + 11, 3.5, self.SATIR - 22), 1.7, 1.7)

            p.setFont(font(13, QFont.Weight.DemiBold))
            p.setPen(tema.METIN)
            ad = r["ag"] + ("  ·  bağlı" if r["aktif"] else "")
            p.drawText(QRectF(18, y + 6, w - 310, 18), SOL, ad)
            p.setFont(font(12))
            p.setPen(tema.SOLUK)
            kopuk = tema.sure_metni(o["kopuk_saat"] * 3600) if o["kopuk_saat"] else "0"
            p.drawText(QRectF(18, y + 24, w - 310, 16), SOL,
                       f"Ort. ping {self._ms(o['ortalama_ping_ms'])}  ·  "
                       f"Jitter {self._ms(o['jitter_ms'])}  ·  "
                       f"Kopuk {kopuk}  ·  {o['kesinti_sayisi']} kesinti")

            trend = r.get("trend") or []
            if trend:
                sparkline_ciz(p, QRectF(w - 300, y + 11, 108, 24), trend, renk)

            p.setFont(font(20, QFont.Weight.DemiBold))
            p.setPen(renk)
            p.drawText(QRectF(w - 160, y + 3, 124, 26), SAG, tema.puan_metni(o["puan"]))
            p.setFont(font(11))
            p.setPen(tema.SILIK)
            p.drawText(QRectF(w - 36, y + 3, 30, 26), SAG, "/10")
            if not o["puan_guvenilir"]:
                p.setFont(font(10))
                p.drawText(QRectF(w - 160, y + 26, 154, 14), SAG, "ön değerlendirme")
            if i < len(self._veri) - 1:
                p.setPen(QPen(QColor(255, 255, 255, 12), 1))
                p.drawLine(QPointF(18, y + self.SATIR - 0.5),
                           QPointF(w - 6, y + self.SATIR - 0.5))


# =============================================================== grafik
class Grafik(QWidget):
    SOLM, SAGM, USTM, ALTM = 50, 14, 10, 28

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._aralik = 300
        self._kova = 1
        self._kovalar = []
        self._bantlar = []
        self._t1 = float(time.time())
        self._t1_goster = self._t1
        self._noktalar = []
        self._harita = None
        self._cache = None
        self._cache_anahtar = None
        self._hover = None
        self._faz = 0.0
        self.nabiz = True
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(520)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._t1_adim)

    # ---------------------------------------------------------- veri
    def veri_ata(self, aralik, kova, kovalar, bantlar, t1):
        degisti = aralik != self._aralik
        self._aralik, self._kova = aralik, kova
        self._kovalar, self._bantlar = kovalar, bantlar
        self._anim.stop()
        if degisti or t1 <= self._t1_goster or (t1 - self._t1_goster) > aralik:
            self._t1 = self._t1_goster = float(t1)
            self._cache = None
            self.update()
        else:
            self._t1 = float(t1)
            self._anim.setStartValue(float(self._t1_goster))
            self._anim.setEndValue(float(t1))
            self._anim.start()

    def faz_ata(self, faz):
        self._faz = faz
        if self.nabiz and self._harita:
            self.update(self._nabiz_alani())

    def _t1_adim(self, v):
        self._t1_goster = float(v)
        self._cache = None
        self.update()

    # ---------------------------------------------------------- yardımcı
    def _plot(self):
        return QRectF(self.SOLM, self.USTM, self.width() - self.SOLM - self.SAGM,
                      self.height() - self.USTM - self.ALTM)

    def _ymax(self):
        degerler = [k[1] for k in self._kovalar if k[1] is not None]
        gerek = max(max(degerler) * 1.25 if degerler else 0, 40)
        for s in (50, 100, 150, 200, 300, 400, 500, 750, 1000, 1500, 2000, 3000, 5000, 10000):
            if gerek <= s:
                return s
        return int(gerek)

    def _x(self, t, plot, t0):
        return plot.left() + (t - t0) / self._aralik * plot.width()

    @staticmethod
    def _y(ms, plot, ymax):
        return plot.bottom() - min(ms, ymax) / ymax * plot.height()

    def _nabiz_alani(self):
        plot, t0, t1, ymax = self._harita
        for b, ort, mx, hata, n in reversed(self._kovalar):
            if ort is not None:
                x = self._x(b + self._kova / 2, plot, t0)
                y = self._y(ort, plot, ymax)
                return QRectF(x - 14, y - 14, 28, 28).toAlignedRect()
        return self.rect()

    # ---------------------------------------------------------- çizim
    def paintEvent(self, e):
        anahtar = (self.width(), self.height(), self.devicePixelRatioF())
        if self._cache is None or self._cache_anahtar != anahtar:
            self._cache = self._statik_ciz(anahtar[2])
            self._cache_anahtar = anahtar
        p = QPainter(self)
        p.setRenderHint(AA)
        p.drawPixmap(0, 0, self._cache)
        self._ust_katman(p)

    def _statik_ciz(self, dpr):
        w, h = self.width(), self.height()
        px = QPixmap(max(1, int(w * dpr)), max(1, int(h * dpr)))
        px.setDevicePixelRatio(dpr)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(AA)

        plot = self._plot()
        t1 = self._t1_goster
        t0 = t1 - self._aralik
        ymax = self._ymax()
        self._harita = (plot, t0, t1, ymax)

        # ızgara ve y etiketleri
        for k in range(5):
            v = ymax * k / 4
            y = self._y(v, plot, ymax)
            p.setPen(QPen(QColor(255, 255, 255, 30 if k == 0 else 13), 1))
            p.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            p.setFont(font(11))
            p.setPen(tema.SILIK)
            etiket = f"{v:.0f} ms" if k == 4 else f"{v:.0f}"
            p.drawText(QRectF(0, y - 9, self.SOLM - 8, 18), SAG, etiket)

        # x etiketleri
        bicim = "%H:%M:%S" if self._aralik <= 300 else "%H:%M"
        p.setFont(font(11))
        p.setPen(tema.SILIK)
        for i in range(5):
            t = t0 + self._aralik * i / 4
            metin = time.strftime(bicim, time.localtime(t))
            x = plot.left() + plot.width() * i / 4
            if i == 0:
                kutu, hiza = QRectF(x, plot.bottom() + 8, 80, 16), SOL
            elif i == 4:
                kutu, hiza = QRectF(x - 80, plot.bottom() + 8, 80, 16), SAG
            else:
                kutu, hiza = QRectF(x - 40, plot.bottom() + 8, 80, 16), ORTA
            p.drawText(kutu, hiza, metin)

        # kesinti bantları
        p.save()
        p.setClipRect(plot.adjusted(-1, -2, 1, 2))
        for bas, bit in self._bantlar:
            xs = max(self._x(bas, plot, t0), plot.left())
            xe = min(self._x(bit, plot, t0), plot.right())
            if xe < plot.left() or xs > plot.right():
                continue
            gen = max(xe - xs, 3.0)
            p.setPen(SIFIR_KALEM)
            p.setBrush(alfali(tema.KOTU, 30))
            p.drawRect(QRectF(xs, plot.top(), gen, plot.height()))
            p.setBrush(alfali(tema.KOTU, 200))
            p.drawRect(QRectF(xs, plot.bottom() - 2, gen, 2))

        # çizgi parçaları
        esik = max(self._kova * 4, 15)
        parcalar, mevcut, onceki = [], [], None
        self._noktalar = []
        for b, ort, mx, hata, n in self._kovalar:
            t = b + self._kova / 2
            self._noktalar.append((t, ort, mx, hata, n))
            if ort is None:
                if mevcut:
                    parcalar.append(mevcut)
                    mevcut = []
                onceki = t
                continue
            if mevcut and onceki is not None and t - onceki > esik:
                parcalar.append(mevcut)
                mevcut = []
            mevcut.append(QPointF(self._x(t, plot, t0), self._y(ort, plot, ymax)))
            onceki = t
        if mevcut:
            parcalar.append(mevcut)

        p.setClipRect(plot.adjusted(-1, -6, 1, 4))
        for pts in parcalar:
            if len(pts) == 1:
                p.setPen(SIFIR_KALEM)
                p.setBrush(tema.VURGU)
                p.drawEllipse(pts[0], 2.4, 2.4)
                continue
            cizgi = QPainterPath(pts[0])
            for a, b in zip(pts, pts[1:]):
                mx_ = (a.x() + b.x()) / 2
                cizgi.cubicTo(QPointF(mx_, a.y()), QPointF(mx_, b.y()), b)
            dolgu = QPainterPath(cizgi)
            dolgu.lineTo(pts[-1].x(), plot.bottom())
            dolgu.lineTo(pts[0].x(), plot.bottom())
            dolgu.closeSubpath()
            g = QLinearGradient(0, plot.top(), 0, plot.bottom())
            g.setColorAt(0, alfali(tema.VURGU, 34))
            g.setColorAt(1, alfali(tema.VURGU, 0))
            p.fillPath(dolgu, g)
            p.setBrush(SIFIR_FIRCA)
            for gen, renk in ((4.5, alfali(tema.VURGU, 14)), (1.8, tema.VURGU)):
                p.setPen(QPen(renk, gen, Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPath(cizgi)

        # kısmi kayıp işaretleri
        p.setPen(SIFIR_KALEM)
        p.setBrush(alfali(tema.KOTU, 230))
        for t, ort, mx, hata, n in self._noktalar:
            if ort is not None and hata:
                p.drawEllipse(QPointF(self._x(t, plot, t0), plot.bottom() - 4), 2, 2)
        p.restore()

        if not any(k[1] is not None for k in self._kovalar) and not self._bantlar:
            p.setFont(font(13))
            p.setPen(tema.SILIK)
            p.drawText(plot, ORTA, "Ölçüm bekleniyor…")
        p.end()
        return px

    def _ust_katman(self, p):
        if not self._harita:
            return
        plot, t0, t1, ymax = self._harita

        # canlı nokta
        if self.nabiz:
            for b, ort, mx, hata, n in reversed(self._kovalar):
                if ort is None:
                    continue
                x = self._x(b + self._kova / 2, plot, t0)
                if x <= plot.right() + 1:
                    y = self._y(ort, plot, ymax)
                    p.setPen(QPen(alfali(tema.VURGU, 90 * (1 - self._faz)), 1.2))
                    p.setBrush(SIFIR_FIRCA)
                    r = 4 + 7 * self._faz
                    p.drawEllipse(QPointF(x, y), r, r)
                    p.setPen(SIFIR_KALEM)
                    p.setBrush(alfali(tema.VURGU, 30))
                    p.drawEllipse(QPointF(x, y), 6.5, 6.5)
                    p.setBrush(tema.VURGU)
                    p.drawEllipse(QPointF(x, y), 3.4, 3.4)
                break

        # imleç
        if self._hover is None or not self._noktalar:
            return
        hx = self._hover
        if hx < plot.left() or hx > plot.right():
            return
        en_yakin, mesafe = None, 1e9
        for nk in self._noktalar:
            d = abs(self._x(nk[0], plot, t0) - hx)
            if d < mesafe:
                en_yakin, mesafe = nk, d
        if en_yakin is None or mesafe > 48:
            return
        t, ort, mx, hata, n = en_yakin
        x = self._x(t, plot, t0)
        if x < plot.left() or x > plot.right():
            return
        p.setPen(QPen(QColor(255, 255, 255, 60), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x, plot.top()), QPointF(x, plot.bottom()))
        ny = plot.bottom() - 6
        if ort is not None:
            ny = self._y(ort, plot, ymax)
            p.setPen(QPen(tema.VURGU, 2))
            p.setBrush(tema.ZEMIN_ALT)
            p.drawEllipse(QPointF(x, ny), 4.4, 4.4)

        zaman = (tema.saat_metni(t, True) if self._aralik <= 3600 else tema.zaman_metni(t))
        satirlar = [(zaman, font(11), tema.SOLUK)]
        if ort is None:
            satirlar.append(("Bağlantı yok", font(14, QFont.Weight.DemiBold), tema.KOTU))
        else:
            satirlar.append((f"{ort:.0f} ms", font(15, QFont.Weight.DemiBold), tema.METIN))
            if n > 1 and mx is not None and mx - ort >= 1:
                satirlar.append((f"en yüksek {mx:.0f} ms", font(11), tema.SOLUK))
        if hata:
            satirlar.append((f"{hata} ölçüm yanıtsız", font(11), tema.UYARI))
        gen = max(QFontMetrics(f).horizontalAdvance(s) for s, f, _ in satirlar) + 24
        yuk = sum(QFontMetrics(f).height() + 2 for _, f, _ in satirlar) + 16
        kx = x + 14 if x + 14 + gen < self.width() - 4 else x - 14 - gen
        ky = max(4, min(ny - yuk - 10, self.height() - yuk - 4))
        kutu = QRectF(kx, ky, gen, yuk)
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(24, 30, 40, 245))
        p.drawRoundedRect(kutu, 9, 9)
        y = ky + 8
        for s, f, renk in satirlar:
            hh = QFontMetrics(f).height()
            p.setFont(f)
            p.setPen(renk)
            p.drawText(QRectF(kx + 12, y, gen - 24, hh), SOL, s)
            y += hh + 2

    def mouseMoveEvent(self, e):
        self._hover = e.position().x()
        self.update()

    def leaveEvent(self, e):
        self._hover = None
        self.update()
