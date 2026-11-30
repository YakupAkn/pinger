"""Güncelleme bildirimi, sürüm notları penceresi ve denetleyici."""
import time

from PySide6.QtCore import QObject, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPalette
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QSystemTrayIcon, QTextBrowser,
                               QVBoxLayout)

import guncelle
import sistem
import surum
import tema

QSS = """
QDialog { background: #151A24; }
QLabel { color: #F3F6FA; background: transparent; }
QLabel#alt { color: #8B95A7; font-size: 13px; }
QLabel#baslik { font-size: 20px; font-weight: 600; }
QLabel#hata { color: #F87171; font-size: 13px; }
QTextBrowser { background: rgba(255,255,255,0.04); color: #DCE3ED;
    border: 1px solid rgba(255,255,255,0.09); border-radius: 10px; padding: 8px; font-size: 13px; }
QPushButton { background: rgba(255,255,255,0.07); color: #F3F6FA; border: 1px solid rgba(255,255,255,0.12);
    border-radius: 9px; padding: 9px 18px; font-size: 13px; font-weight: 600; }
QPushButton:hover { background: rgba(255,255,255,0.12); }
QPushButton:disabled { color: #566072; }
QPushButton#birincil { background: #5AB4E6; color: #0B0E13; border: none; }
QPushButton#birincil:hover { background: #7CC4EC; }
QPushButton#birincil:disabled { background: #2C4A5C; color: #7B8EA0; }
QProgressBar { background: rgba(255,255,255,0.07); border: none; border-radius: 4px; height: 8px; }
QProgressBar::chunk { background: #5AB4E6; border-radius: 4px; }
"""


class _KontrolIsi(QThread):
    sonuc = Signal(object)
    hata = Signal(str)

    def run(self):
        try:
            self.sonuc.emit(guncelle.kontrol_et())
        except Exception as e:  # ağ yok, hız sınırı vb. - sessizce sonraki denemeye
            self.hata.emit(str(e))


class _IndirIsi(QThread):
    ilerleme = Signal(int)
    bitti = Signal(str)
    hata = Signal(str)

    def __init__(self, varlik):
        super().__init__()
        self._v = varlik

    def run(self):
        try:
            self.bitti.emit(guncelle.indir(self._v, self.ilerleme.emit))
        except Exception as e:
            self.hata.emit(str(e))


class GuncellemePenceresi(QDialog):
    guncelle_istendi = Signal()
    ertele_istendi = Signal()

    def __init__(self, bilgi, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pinger güncellemesi")
        self.setWindowIcon(QIcon(tema.logo_pixmap(128)))
        self.setStyleSheet(QSS)
        self.setMinimumWidth(560)
        self.resize(580, 470)
        self._karar_verildi = False

        k = QVBoxLayout(self)
        k.setContentsMargins(26, 24, 26, 22)
        k.setSpacing(6)
        b = QLabel("Yeni sürüm var")
        b.setObjectName("baslik")
        k.addWidget(b)
        alt = QLabel(f"Pinger v{bilgi['surum']} yayınlandı  ·  şu anki sürüm v{surum.SURUM}")
        alt.setObjectName("alt")
        k.addWidget(alt)
        k.addSpacing(10)
        k.addWidget(self._etiket("Sürüm notları", "alt"))

        self.notlar = QTextBrowser()
        self.notlar.setOpenExternalLinks(True)
        pal = self.notlar.palette()
        pal.setColor(QPalette.ColorRole.Link, QColor("#5AB4E6"))
        self.notlar.setPalette(pal)
        self.notlar.document().setDefaultStyleSheet(
            "a{color:#5AB4E6;} code{color:#FBBF24;} h1,h2,h3{color:#F3F6FA;}")
        self.notlar.setMarkdown(bilgi["notlar"] or "_Bu sürüm için açıklama girilmemiş._")
        # Qt markdown bağlantılarını koyu mavi çizer; koyu zeminde okunsun diye rengi değiştir
        self.notlar.setHtml(self.notlar.toHtml().replace("#0000ff", "#5AB4E6"))
        k.addWidget(self.notlar, 1)
        k.addSpacing(8)

        self.cubuk = QProgressBar()
        self.cubuk.setTextVisible(False)
        self.cubuk.setRange(0, 100)
        self.cubuk.hide()
        k.addWidget(self.cubuk)
        self.durum = QLabel("")
        self.durum.setObjectName("alt")
        self.durum.hide()
        k.addWidget(self.durum)
        self.hata = QLabel("")
        self.hata.setObjectName("hata")
        self.hata.setWordWrap(True)
        self.hata.hide()
        k.addWidget(self.hata)
        k.addSpacing(8)

        s = QHBoxLayout()
        s.addStretch()
        self.b_ertele = QPushButton("Daha sonra hatırlat")
        self.b_ertele.clicked.connect(self._ertele)
        otomatik = bool(bilgi.get("varlik")) and bilgi.get("tur") != "yok"
        self.b_guncelle = QPushButton("Güncelle" if otomatik else "Sürüm sayfasını aç")
        self.b_guncelle.setObjectName("birincil")
        self.b_guncelle.setDefault(True)
        self.b_guncelle.clicked.connect(self._guncelle)
        s.addWidget(self.b_ertele)
        s.addSpacing(8)
        s.addWidget(self.b_guncelle)
        k.addLayout(s)

    @staticmethod
    def _etiket(metin, ad):
        e = QLabel(metin)
        e.setObjectName(ad)
        return e

    def _guncelle(self):
        self._karar_verildi = True
        self.hata.hide()
        self.guncelle_istendi.emit()

    def _ertele(self):
        self._karar_verildi = True
        self.ertele_istendi.emit()
        self.close()

    def indiriliyor(self, var):
        self.b_guncelle.setEnabled(not var)
        self.b_ertele.setEnabled(not var)
        self.cubuk.setVisible(var)
        self.durum.setVisible(var)
        if var:
            self.cubuk.setValue(0)
            self.durum.setText("İndiriliyor…")

    def ilerleme(self, yuzde):
        self.cubuk.setValue(yuzde)
        self.durum.setText("İndiriliyor…" if yuzde < 100 else "Kuruluyor, Pinger yeniden başlayacak…")

    def hata_goster(self, metin):
        self.indiriliyor(False)
        self.hata.setText(f"Güncelleme yapılamadı: {metin}")
        self.hata.show()
        self.b_guncelle.setText("Sürüm sayfasını aç")

    def closeEvent(self, e):
        # Pencereyi X ile kapatmak = "Daha sonra hatırlat"
        if not self._karar_verildi and self.b_ertele.isEnabled():
            self.ertele_istendi.emit()
        super().closeEvent(e)


class GuncellemeYoneticisi(QObject):
    """Açılışta ve her 6 saatte release kontrolü; bildirim + notlar penceresi."""

    def __init__(self, tray, menu_eylemi, cikis, parent=None):
        super().__init__(parent)
        self.tray, self.eylem, self.cikis = tray, menu_eylemi, cikis
        self.bekleyen = None
        self._bildirilen = set()
        self._elle = False
        self._is = None
        self._indir = None
        self._pencere = None
        self.eylem.setVisible(False)
        self.eylem.triggered.connect(lambda _=False: self.pencere_goster())
        self._zaman = QTimer(self)
        self._zaman.setInterval(guncelle.KONTROL_ARALIK_SN * 1000)
        self._zaman.timeout.connect(self.kontrol)
        self._zaman.start()
        QTimer.singleShot(15000, self.kontrol)   # açılıştan 15 sn sonra

    # ------------------------------------------------------------ kontrol
    def kontrol(self, elle=False):
        if self._is is not None and self._is.isRunning():
            return
        self._elle = bool(elle)
        self._is = _KontrolIsi()
        self._is.sonuc.connect(self._sonuc)
        self._is.hata.connect(self._kontrol_hatasi)
        self._is.start()

    def _kontrol_hatasi(self, _mesaj):
        if self._elle:
            self.tray.showMessage("Güncelleme denetlenemedi",
                                  "GitHub'a ulaşılamadı. Daha sonra tekrar dene.",
                                  QSystemTrayIcon.MessageIcon.Warning, 6000)

    def _sonuc(self, bilgi):
        if bilgi is None:
            self.bekleyen = None
            self.eylem.setVisible(False)
            if self._elle:
                self.tray.showMessage("Pinger güncel", f"v{surum.SURUM} en son sürüm.",
                                      QSystemTrayIcon.MessageIcon.Information, 5000)
            return
        self.bekleyen = bilgi
        self.eylem.setText(f"Güncelleme var: v{bilgi['surum']}")
        self.eylem.setVisible(True)
        if self._elle:
            self.pencere_goster()
            return
        ayar = sistem.ayar_oku()
        if (ayar.get("ertele_tag") == bilgi["tag"]
                and time.time() < float(ayar.get("ertele_ts", 0)) + guncelle.ERTELE_SN):
            return                       # "daha sonra" süresi dolmadı
        if bilgi["tag"] in self._bildirilen:
            return
        self._bildirilen.add(bilgi["tag"])
        self.tray.showMessage("Yeni Pinger sürümü var",
                              f"v{bilgi['surum']} yayınlandı (şu an v{surum.SURUM}).",
                              QSystemTrayIcon.MessageIcon.Information, 10000)
        self.pencere_goster()

    # ------------------------------------------------------------ pencere
    def pencere_goster(self):
        if not self.bekleyen:
            return
        if self._pencere is not None and self._pencere.isVisible():
            self._pencere.raise_()
            self._pencere.activateWindow()
            return
        self._pencere = GuncellemePenceresi(self.bekleyen)
        self._pencere.guncelle_istendi.connect(self._guncelle)
        self._pencere.ertele_istendi.connect(self._ertele)
        self._pencere.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self._pencere.show()
        self._pencere.raise_()
        self._pencere.activateWindow()

    def _ertele(self):
        if self.bekleyen:
            sistem.ayar_yaz(ertele_tag=self.bekleyen["tag"], ertele_ts=time.time())
            self._bildirilen.discard(self.bekleyen["tag"])   # süre dolunca yeniden bildir

    def _guncelle(self):
        b = self.bekleyen
        if not b:
            return
        if not b.get("varlik") or b.get("tur") == "yok":
            QDesktopServices.openUrl(QUrl(b["sayfa"]))
            self._pencere.close()
            return
        self._pencere.indiriliyor(True)
        self._indir = _IndirIsi(b["varlik"])
        self._indir.ilerleme.connect(self._pencere.ilerleme)
        self._indir.bitti.connect(self._indirildi)
        self._indir.hata.connect(self._indirme_hatasi)
        self._indir.start()

    def _indirme_hatasi(self, mesaj):
        if self._pencere is not None:
            self._pencere.hata_goster(mesaj)
            self._pencere._karar_verildi = False

    def _indirildi(self, yol):
        try:
            tamam = guncelle.uygula(yol, self.bekleyen["tur"])
        except Exception as e:
            self._indirme_hatasi(str(e))
            return
        if tamam:
            QTimer.singleShot(400, self.cikis)    # kurulum/yeniden başlatma devralır
        else:
            self._indirme_hatasi("Bu kurulum türü için otomatik güncelleme yok.")
