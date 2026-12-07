"""Kesinti ve ağ listeleri için arama, neden/tarih filtresi ve sıralama."""
import time

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QHBoxLayout, QLineEdit, QMenu, QToolButton,
                               QWidget)

import tema

QSS = """
QLineEdit { background: rgba(255,255,255,0.05); color: #F3F6FA;
    border: 1px solid rgba(255,255,255,0.10); border-radius: 9px;
    padding: 6px 10px; font-size: 12px; }
QLineEdit:focus { border: 1px solid rgba(120,170,255,0.55); }
QToolButton { background: rgba(255,255,255,0.05); color: #C9D2DF;
    border: 1px solid rgba(255,255,255,0.10); border-radius: 9px;
    padding: 6px 11px; font-size: 12px; }
QToolButton:hover { background: rgba(255,255,255,0.10); color: #F3F6FA; }
QToolButton::menu-indicator { image: none; width: 0; }
"""

NEDENLER = [("hepsi", "Tüm nedenler"), ("internet", "İnternet"),
            ("yerel", "Yerel ağ"), ("wifi", "Wi-Fi"),
            ("bilinmiyor", "Bilinmiyor")]
TARIHLER = [(0, "Tüm zamanlar"), (24, "Son 24 saat"), (168, "Son 7 gün"),
            (720, "Son 30 gün")]
SIRA_KESINTI = [("yeni", "En yeni"), ("eski", "En eski"), ("uzun", "En uzun")]
SIRA_AG = [("son", "Son görülen"), ("puan_yuksek", "Puan (yüksek)"),
           ("puan_dusuk", "Puan (düşük)"), ("ad", "Ağ adı")]


def _tr(metin):
    """Türkçe karakterleri sadeleştirip küçük harfe çevirir (arama için)."""
    return (metin or "").casefold().replace("ı", "i").replace("i̇", "i")


def _uyar(arama, *parcalar):
    terimler = _tr(arama).split()
    if not terimler:
        return True
    metin = _tr(" ".join(str(p) for p in parcalar if p))
    return all(t in metin for t in terimler)


class SecimDugme(QToolButton):
    """Açılır menüden tek seçenek seçtiren, seçimi metninde gösteren düğme."""

    secildi = Signal(object)

    def __init__(self, on_ek, secenekler, parent=None):
        super().__init__(parent)
        self._on_ek = on_ek
        self._secenekler = []
        self._veri = None
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._menu = QMenu(self)
        self.setMenu(self._menu)
        self.secenekleri_ata(secenekler, yay=False)

    @property
    def veri(self):
        return self._veri

    def secenekleri_ata(self, secenekler, secili=None, yay=False):
        self._menu.clear()
        self._secenekler = list(secenekler)
        for veri, ad in self._secenekler:
            eylem = self._menu.addAction(ad)
            eylem.setCheckable(True)
            eylem.triggered.connect(lambda _=False, v=veri: self.sec(v))
        self.sec(secili if secili is not None else self._secenekler[0][0],
                 yay=yay)

    def sec(self, veri, yay=True):
        self._veri = veri
        ad = next((a for v, a in self._secenekler if v == veri), str(veri))
        self.setText(f"{self._on_ek} · {ad}  ▾")
        for eylem in self._menu.actions():
            eylem.setChecked(eylem.text() == ad)
        if yay:
            self.secildi.emit(veri)


class FiltreCubugu(QWidget):
    """Arama kutusu + neden, tarih ve sıralama seçimleri."""

    degisti = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(QSS)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.arama = QLineEdit()
        self.arama.setPlaceholderText("Ara: ağ, neden veya tarih…")
        self.arama.setClearButtonEnabled(True)
        self.arama.setFixedWidth(240)
        self.arama.textChanged.connect(self._yay)
        h.addWidget(self.arama)

        self.neden = SecimDugme("Neden", NEDENLER)
        self.tarih = SecimDugme("Tarih", TARIHLER)
        self.sira = SecimDugme("Sıra", SIRA_KESINTI)
        for dugme in (self.neden, self.tarih, self.sira):
            dugme.secildi.connect(self._yay)
            h.addWidget(dugme)
        h.addStretch()

    def _yay(self, *_):
        self.degisti.emit()

    @property
    def etkin(self):
        return (bool(self.arama.text().strip())
                or self.neden.veri != "hepsi" or bool(self.tarih.veri))

    def _t0(self):
        saat = self.tarih.veri or 0
        return 0 if not saat else int(time.time()) - saat * 3600

    def kesintileri(self, liste):
        t0 = self._t0()
        arama = self.arama.text()
        neden = self.neden.veri
        simdi = int(time.time())
        secili = []
        for k in liste:
            if neden != "hepsi" and k.get("neden") != neden:
                continue
            bit = k["bit"] if k["bit"] is not None else simdi
            if t0 and bit < t0:
                continue
            if not _uyar(arama, k.get("ag") or "",
                         tema.NEDEN_ETIKET.get(k.get("neden"), ""),
                         time.strftime("%d.%m.%Y %H:%M", time.localtime(k["bas"]))):
                continue
            secili.append(k)

        sira = self.sira.veri
        if sira == "eski":
            secili.sort(key=lambda k: k["bas"])
        elif sira == "uzun":
            secili.sort(key=lambda k: -((k["bit"] if k["bit"] is not None
                                         else simdi) - k["bas"]))
        else:
            secili.sort(key=lambda k: -k["bas"])
        return secili

    def aglari(self, satirlar, kesintiler):
        t0 = self._t0()
        arama = self.arama.text()
        neden = self.neden.veri
        simdi = int(time.time())

        uygun = None
        if neden != "hepsi":
            uygun = set()
            for k in kesintiler:
                if k.get("neden") != neden:
                    continue
                bit = k["bit"] if k["bit"] is not None else simdi
                if t0 and bit < t0:
                    continue
                if k.get("ag"):
                    uygun.add(k["ag"])

        secili = []
        for r in satirlar:
            if not _uyar(arama, r["ag"]):
                continue
            if t0 and (r.get("son") or 0) < t0:
                continue
            if uygun is not None and r["ag"] not in uygun:
                continue
            secili.append(r)

        sira = self.sira.veri
        if sira == "puan_dusuk":
            secili.sort(key=lambda r: r["ozet"]["puan"])
        elif sira == "son":
            secili.sort(key=lambda r: -(r.get("son") or 0))
        elif sira == "ad":
            secili.sort(key=lambda r: _tr(r["ag"]))
        else:
            secili.sort(key=lambda r: -r["ozet"]["puan"])
        return secili
