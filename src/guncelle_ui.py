"""Güncelleme bildirimi, sürüm notları penceresi ve denetleyici.

Güncelleme akışı üç aşamalı bir wizard olarak sunulur:
  1. Sürüm notları + karar (güncelle / sürümü atla / daha sonra hatırlat)
  2. İndirme ilerlemesi (hata oluştuğunda tekrar dene)
  3. Yeniden başlatma onayı
"""
import time

from PySide6.QtCore import QObject, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPalette
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QStackedWidget, QSystemTrayIcon,
                               QTextBrowser, QVBoxLayout, QWidget)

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

SAYFA_NOTLAR = 0
SAYFA_INDIRIM = 1
SAYFA_YENIDEN_BASLAT = 2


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
    atla_istendi = Signal(str)  # tag

    def __init__(self, bilgi, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pinger güncellemesi")
        self.setWindowIcon(QIcon(tema.logo_pixmap(128)))
        self.setStyleSheet(QSS)
        self.setMinimumWidth(620)
        self.resize(700, 560)
        self._bilgi = bilgi
        self._karar_verildi = False
        self._indir = None
        self._hata = False

        self._k = QStackedWidget(self)
        ana = QVBoxLayout(self)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(0)
        ana.addWidget(self._k)

        self._sayfa_notlari_olustur()
        self._sayfa_indir_olustur()
        self._sayfa_yeniden_baslat_olustur()

        self._k.setCurrentIndex(SAYFA_NOTLAR)

    # ------------------------------------------------------------ sayfa 1: notlar ve karar
    def _sayfa_notlari_olustur(self):
        w = QWidget()
        k = QVBoxLayout(w)
        k.setContentsMargins(30, 26, 30, 24)
        k.setSpacing(8)

        b = QLabel("Yeni sürüm var")
        b.setObjectName("baslik")
        k.addWidget(b)
        alt = QLabel(f"Pinger v{self._bilgi['surum']} yayınlandı  ·  şu anki sürüm v{surum.SURUM}")
        alt.setObjectName("alt")
        k.addWidget(alt)
        k.addSpacing(12)

        k.addWidget(self._etiket("Sürüm notları", "alt"))
        self.notlar = QTextBrowser()
        self.notlar.setOpenExternalLinks(True)
        pal = self.notlar.palette()
        pal.setColor(QPalette.ColorRole.Link, QColor("#5AB4E6"))
        self.notlar.setPalette(pal)
        self.notlar.document().setDefaultStyleSheet(
            "a{color:#5AB4E6;} code{color:#FBBF24;} h1,h2,h3{color:#F3F6FA;}")
        self.notlar.setMarkdown(self._bilgi["notlar"] or "_Bu sürüm için açıklama girilmemiş._")
        self.notlar.setHtml(self.notlar.toHtml().replace("#0000ff", "#5AB4E6"))
        k.addWidget(self.notlar, 1)
        k.addSpacing(10)

        self.hata = QLabel("")
        self.hata.setObjectName("hata")
        self.hata.setWordWrap(True)
        self.hata.hide()
        k.addWidget(self.hata)

        s = QHBoxLayout()
        s.addStretch()
        self.b_atla = QPushButton("Bu sürümü atla")
        self.b_atla.clicked.connect(lambda: self._karar("atla"))
        self.b_ertele = QPushButton("Daha sonra hatırlat")
        self.b_ertele.clicked.connect(lambda: self._karar("ertele"))
        self.b_guncelle = QPushButton("Güncelleye devam et")
        self.b_guncelle.setObjectName("birincil")
        self.b_guncelle.setDefault(True)
        self.b_guncelle.clicked.connect(lambda: self._karar("guncelle"))
        s.addWidget(self.b_atla)
        s.addSpacing(8)
        s.addWidget(self.b_ertele)
        s.addSpacing(8)
        s.addWidget(self.b_guncelle)
        k.addLayout(s)

        self._k.addWidget(w)

    # ------------------------------------------------------------ sayfa 2: indirme
    def _sayfa_indir_olustur(self):
        w = QWidget()
        k = QVBoxLayout(w)
        k.setContentsMargins(30, 26, 30, 24)
        k.setSpacing(10)

        b = QLabel("Güncelleme indiriliyor")
        b.setObjectName("baslik")
        k.addWidget(b)
        self.indir_alt = QLabel("")
        self.indir_alt.setObjectName("alt")
        k.addWidget(self.indir_alt)
        k.addSpacing(16)

        self.cubuk = QProgressBar()
        self.cubuk.setTextVisible(False)
        self.cubuk.setRange(0, 100)
        self.cubuk.setValue(0)
        k.addWidget(self.cubuk)
        self.durum = QLabel("Hazırlanıyor…")
        self.durum.setObjectName("alt")
        k.addWidget(self.durum)
        k.addSpacing(10)

        self.hata_indir = QLabel("")
        self.hata_indir.setObjectName("hata")
        self.hata_indir.setWordWrap(True)
        self.hata_indir.hide()
        k.addWidget(self.hata_indir)
        k.addSpacing(8)

        s = QHBoxLayout()
        s.addStretch()
        self.b_tekrar = QPushButton("Tekrar dene")
        self.b_tekrar.clicked.connect(self._tekrar_dene)
        self.b_tekrar.hide()
        self.b_iptal = QPushButton("İptal")
        self.b_iptal.clicked.connect(self.reject)
        s.addWidget(self.b_tekrar)
        s.addSpacing(8)
        s.addWidget(self.b_iptal)
        k.addLayout(s)

        self._k.addWidget(w)

    # ------------------------------------------------------------ sayfa 3: yeniden başlatma
    def _sayfa_yeniden_baslat_olustur(self):
        w = QWidget()
        k = QVBoxLayout(w)
        k.setContentsMargins(30, 26, 30, 24)
        k.setSpacing(10)

        b = QLabel("Yükleme tamamlandı")
        b.setObjectName("baslik")
        k.addWidget(b)
        self.bitis_alt = QLabel("Pinger güncellemeyi uygulamak için yeniden başlatılacak.")
        self.bitis_alt.setObjectName("alt")
        k.addWidget(self.bitis_alt)
        k.addSpacing(24)

        s = QHBoxLayout()
        s.addStretch()
        # Güncelleme arka planda zaten başlatıldı (kurulum / taşınabilir betik
        # eski sürecin kapanmasını bekliyor). Uygulamayı kapatmadan güncelleme
        # uygulanamaz; bu yüzden tek seçenek gerçekten kapatıp yeniden başlatmak.
        self.b_baslat = QPushButton("Yeniden başlat")
        self.b_baslat.setObjectName("birincil")
        self.b_baslat.setDefault(True)
        self.b_baslat.clicked.connect(self._yeniden_baslat)
        s.addWidget(self.b_baslat)
        k.addLayout(s)

        self._k.addWidget(w)

    # ------------------------------------------------------------ işlemler
    @staticmethod
    def _etiket(metin, ad):
        e = QLabel(metin)
        e.setObjectName(ad)
        return e

    def _yeniden_baslat(self):
        """Uygulamayı gerçekten kapatır; arka plandaki güncelleyici yeniden açar."""
        self.guncelle_istendi.emit()
        self.accept()

    def _karar(self, secim):
        self._karar_verildi = True
        self.hata.hide()
        if secim == "atla":
            self.atla_istendi.emit(self._bilgi["tag"])
            self.reject()
        elif secim == "ertele":
            self.ertele_istendi.emit()
            self.reject()
        else:  # guncelle
            self._baslat_indirme()

    def _baslat_indirme(self):
        b = self._bilgi
        if not b.get("varlik") or b.get("tur") == "yok":
            QDesktopServices.openUrl(QUrl(b["sayfa"]))
            self.accept()
            return
        self._k.setCurrentIndex(SAYFA_INDIRIM)
        self.indir_alt.setText(f"v{b['surum']} indiriliyor…")
        self.cubuk.setValue(0)
        self.durum.setText("İndiriliyor…")
        self.hata_indir.hide()
        self.b_tekrar.hide()
        self.b_iptal.setEnabled(True)
        self._indir = _IndirIsi(b["varlik"])
        self._indir.ilerleme.connect(self._ilerleme)
        self._indir.bitti.connect(self._indirildi)
        self._indir.hata.connect(self._indirme_hatasi)
        self._indir.start()

    def _ilerleme(self, yuzde):
        self.cubuk.setValue(yuzde)
        self.durum.setText("İndiriliyor…" if yuzde < 100 else "Doğrulanıyor ve hazırlanıyor…")

    def _indirme_hatasi(self, mesaj):
        self._hata = True
        self.b_iptal.setEnabled(True)
        self.b_tekrar.show()
        self.durum.hide()
        self.cubuk.hide()
        self.hata_indir.setText(f"Güncelleme indirilemedi: {mesaj}")
        self.hata_indir.show()

    def _tekrar_dene(self):
        self.hata_indir.hide()
        self.b_tekrar.hide()
        self.cubuk.show()
        self.cubuk.setValue(0)
        self.durum.show()
        self.durum.setText("İndiriliyor…")
        self._baslat_indirme()

    def _indirildi(self, yol):
        try:
            tamam = guncelle.uygula(yol, self._bilgi["tur"])
        except Exception as e:
            self._indirme_hatasi(str(e))
            return
        if tamam:
            self._k.setCurrentIndex(SAYFA_YENIDEN_BASLAT)
        else:
            self._indirme_hatasi("Bu kurulum türü için otomatik güncelleme yok.")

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
        self._atlanan = set()       # kullanıcı tarafından atlanan etiketler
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
        # Kullanıcı bu sürümü atlamışsa tekrar sorma
        if bilgi["tag"] in self._atlanan:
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
        self._pencere.ertele_istendi.connect(self._ertele)
        self._pencere.atla_istendi.connect(self._atla)
        self._pencere.guncelle_istendi.connect(self.cikis)
        self._pencere.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self._pencere.show()
        self._pencere.raise_()
        self._pencere.activateWindow()

    def _ertele(self):
        if self.bekleyen:
            sistem.ayar_yaz(ertele_tag=self.bekleyen["tag"], ertele_ts=time.time())
            self._bildirilen.discard(self.bekleyen["tag"])   # süre dolunca yeniden bildir

    def _atla(self, tag):
        """Kullanıcı bu sürümü atladıysa bir daha sorma."""
        self._atlanan.add(tag)
        self.bekleyen = None
        self.eylem.setVisible(False)

    def _guncelle(self):
        b = self.bekleyen
        if not b:
            return
        if not b.get("varlik") or b.get("tur") == "yok":
            QDesktopServices.openUrl(QUrl(b["sayfa"]))
            if self._pencere is not None:
                self._pencere.close()
            return
        if self._pencere is not None:
            self._pencere._baslat_indirme()
