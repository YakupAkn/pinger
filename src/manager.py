"""Pinger for Manager - ağdaki cihazları izleyen ayrı giriş noktası.

Normal Pinger'dan bağımsız çalışır; kendi veri klasörünü ve tek kopya
soketini kullanır. Ortak ağ/veri yardımcılarını (sistem, cihaz, olcum)
yeniden kullanır.
"""
import ctypes
import os
import sys
import time

from PySide6.QtCore import QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QHBoxLayout,
                               QHeaderView, QInputDialog, QLabel, QMenu,
                               QMessageBox, QPushButton, QSystemTrayIcon,
                               QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

import cihaz
import sistem
import tema
from widgets import Logo, Segment

sistem.uygulama_ayarla("manager")

QSS = """
QWidget#kok { background: #0F141C; }
QLabel { color: #E7ECF3; background: transparent; }
QLabel#baslik { color: #F3F6FA; font-size: 20px; font-weight: 600; }
QLabel#alt { color: #8B95A7; font-size: 12.5px; }
QLabel#ozet { color: #E7ECF3; font-size: 14px; font-weight: 600; }
QLabel#not { color: #717B8C; font-size: 12px; }
QPushButton { background: #1C2431; color: #E7ECF3; border: 1px solid #2E3746;
    border-radius: 9px; padding: 8px 15px; font-size: 13px; }
QPushButton:hover { background: #232D3C; }
QPushButton#birincil { background: #256D93; border-color: #2F86B4; font-weight: 600; }
QPushButton#birincil:hover { background: #2C7FA9; }
QTableWidget { background: #121822; alternate-background-color: #141B26;
    color: #E7ECF3; border: 1px solid #232C39; border-radius: 12px;
    gridline-color: transparent; selection-background-color: #24344A;
    selection-color: #FFFFFF; font-size: 13px; }
QHeaderView::section { background: #171F2B; color: #8B95A7; border: none;
    padding: 9px 10px; font-size: 11px; font-weight: 700; }
QTableWidget::item { padding: 7px 8px; border-bottom: 1px solid #1B2330; }
QScrollBar:vertical { background: transparent; width: 9px; }
QScrollBar::handle:vertical { background: #2A3442; border-radius: 4px;
    min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


class TaramaThread(QThread):
    bitti = Signal(object)

    def __init__(self, db_yolu):
        super().__init__()
        self._db_yolu = db_yolu

    def run(self):
        depo = cihaz.CihazDepo(self._db_yolu)
        try:
            sonuc = cihaz.Tarayici(depo).tara()
        except Exception as e:
            sonuc = {"hata": str(e)[:160], "cihazlar": depo.hepsi(), "ag": None,
                     "ip": None, "cevrimici": 0}
        finally:
            depo.kapat()
        self.bitti.emit(sonuc)


class YoneticiPenceresi(QWidget):
    def __init__(self, depo, tray_var=True):
        super().__init__()
        self.depo = depo
        self._thread = None
        self._tray_var = tray_var
        self._cikiyor = False
        self.aralik_sn = 15 if sistem.ayar_oku().get("tarama_araligi_sn") == 15 else 30

        self.setObjectName("kok")
        self.setWindowTitle("Pinger for Manager")
        self.setWindowIcon(QIcon(tema.logo_pixmap(256)))
        self.setMinimumSize(860, 560)
        self.setStyleSheet(QSS)
        self._kur()
        self._tepsi_kur()

        self._zaman = QTimer(self)
        self._zaman.timeout.connect(self.tarama_baslat)
        self._zaman.setInterval(self.aralik_sn * 1000)
        self._zaman.start()
        QTimer.singleShot(1500, self.tarama_baslat)

    # ------------------------------------------------------------ arayüz
    def _kur(self):
        kok = QVBoxLayout(self)
        kok.setContentsMargins(26, 22, 26, 20)
        kok.setSpacing(14)

        ust = QHBoxLayout()
        ust.setSpacing(10)
        ust.addWidget(Logo())
        bas = QVBoxLayout()
        bas.setSpacing(1)
        b = QLabel("Pinger for Manager")
        b.setObjectName("baslik")
        bas.addWidget(b)
        alt = QLabel("Ağdaki cihazlar · ARP + ping taraması")
        alt.setObjectName("alt")
        bas.addWidget(alt)
        ust.addLayout(bas)
        ust.addStretch()
        self.durum = QLabel("Hazır")
        self.durum.setObjectName("alt")
        ust.addWidget(self.durum, 0, Qt.AlignmentFlag.AlignVCenter)
        kok.addLayout(ust)

        satir = QHBoxLayout()
        satir.setSpacing(10)
        self.ozet = QLabel("Henüz tarama yapılmadı")
        self.ozet.setObjectName("ozet")
        satir.addWidget(self.ozet, 0, Qt.AlignmentFlag.AlignVCenter)
        satir.addStretch()
        satir.addWidget(QLabel("Tarama aralığı"))
        self.segment = Segment(["15 sn", "30 sn"], 0 if self.aralik_sn == 15 else 1)
        self.segment.secildi.connect(self._aralik_degisti)
        satir.addWidget(self.segment)
        self.tara_dugme = QPushButton("Şimdi tara")
        self.tara_dugme.setObjectName("birincil")
        self.tara_dugme.clicked.connect(self.tarama_baslat)
        satir.addWidget(self.tara_dugme)
        kok.addLayout(satir)

        self.tablo = QTableWidget(0, 6)
        self.tablo.setHorizontalHeaderLabels(
            ["CİHAZ", "IP ADRESİ", "MAC", "ÜRETİCİ", "DURUM", "SON GÖRÜLME"])
        self.tablo.setAlternatingRowColors(True)
        self.tablo.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tablo.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tablo.verticalHeader().setVisible(False)
        self.tablo.doubleClicked.connect(lambda _: self._yeniden_adlandir())
        h = self.tablo.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(1, 6):
            h.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        kok.addWidget(self.tablo, 1)

        alt_satir = QHBoxLayout()
        self.yeniden_ad = QPushButton("Yeniden adlandır")
        self.yeniden_ad.clicked.connect(self._yeniden_adlandir)
        alt_satir.addWidget(self.yeniden_ad)
        alt_satir.addStretch()
        kok.addLayout(alt_satir)

        not_ = QLabel(
            "Telefonlar uyku sırasında ping'e yanıt vermeyebilir; cihazlar ARP "
            "tablosundan da okunur. Bir cihaz 3 tarama üst üste görünmezse "
            "çevrimdışı sayılır. Rastgele MAC kullanan telefonlarda aynı cihaz "
            "farklı satır olarak görünebilir; satıra çift tıklayıp ad verin. "
            "Misafir/okul ağlarında cihaz izolasyonu nedeniyle liste eksik olabilir.")
        not_.setObjectName("not")
        not_.setWordWrap(True)
        kok.addWidget(not_)

    def _tepsi_kur(self):
        self.tray = None
        if not self._tray_var:
            return
        self.tray = QSystemTrayIcon(QIcon(tema.logo_pixmap(64)), self)
        menu = QMenu()
        menu.addAction("Pencereyi aç", self._goster)
        menu.addAction("Şimdi tara", self.tarama_baslat)
        self.eylem_baslangic = QAction("Windows başlangıcına ekle", menu)
        self.eylem_baslangic.triggered.connect(self._baslangic_degistir)
        menu.addAction(self.eylem_baslangic)
        menu.addSeparator()
        menu.addAction("Çıkış", self.cik)
        menu.aboutToShow.connect(self._menu_yenile)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda n: self._goster() if n == QSystemTrayIcon.ActivationReason.Trigger
            else None)
        self.tray.setToolTip("Pinger for Manager")
        self.tray.show()

    def _menu_yenile(self):
        self.eylem_baslangic.setText(
            "Windows başlangıcından kaldır" if sistem.baslangicta_mi()
            else "Windows başlangıcına ekle")

    def _baslangic_degistir(self):
        try:
            sistem.baslangic_ayarla(not sistem.baslangicta_mi())
        except OSError:
            pass

    def _aralik_degisti(self, i):
        self.aralik_sn = 15 if i == 0 else 30
        sistem.ayar_yaz(tarama_araligi_sn=self.aralik_sn)
        self._zaman.setInterval(self.aralik_sn * 1000)

    # ------------------------------------------------------------ tarama
    def tarama_baslat(self):
        if self._thread is not None:
            return
        self._thread = TaramaThread(self.depo.yol)
        self._thread.bitti.connect(self._tarama_bitti)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()
        self.tara_dugme.setEnabled(False)
        self.durum.setText("Taranıyor…")

    def _tarama_bitti(self, sonuc):
        self._thread = None
        self.tara_dugme.setEnabled(True)
        if sonuc.get("hata"):
            self.durum.setText("Tarama hatası")
            self.ozet.setText(sonuc["hata"])
            return
        cihazlar = sonuc.get("cihazlar") or []
        cevrimici = sum(1 for c in cihazlar if c["cevrimici"])
        self.ozet.setText(f"{cevrimici} cihaz bağlı · {len(cihazlar)} cihaz biliniyor")
        ag = sonuc.get("ag")
        self.durum.setText(f"{ag} · {tema.saat_metni(time.time(), True)}"
                           if ag else tema.saat_metni(time.time(), True))
        self._tablo_doldur(cihazlar)
        if self.tray is not None:
            self.tray.setToolTip(f"Pinger for Manager · {cevrimici} cihaz bağlı")

    def _tablo_doldur(self, cihazlar):
        secili = self._secili_mac()
        self.tablo.setRowCount(len(cihazlar))
        for i, c in enumerate(cihazlar):
            ad = c["ad"] or c["host"] or c["vendor"] or "Cihaz"
            if c["benim"]:
                ad = "Bu cihaz" + (f" · {c['host']}" if c["host"] else "")
            degerler = [
                ad,
                c["ip"] or "—",
                c["mac"],
                c["vendor"] or "Bilinmiyor",
                "Bağlı" if c["cevrimici"] else "Çevrimdışı",
                ("şimdi" if c["cevrimici"]
                 else tema.sure_metni(max(0, time.time() - (c["son"] or 0))) + " önce"),
            ]
            for j, metin in enumerate(degerler):
                it = QTableWidgetItem(metin)
                if j == 0:
                    it.setData(Qt.ItemDataRole.UserRole, c["mac"])
                if j == 4:
                    it.setForeground(QColor(tema.IYI if c["cevrimici"] else tema.SILIK))
                elif j == 5:
                    it.setForeground(QColor(tema.SOLUK))
                elif j == 2:
                    it.setForeground(QColor(tema.SOLUK))
                self.tablo.setItem(i, j, it)
            if secili and c["mac"] == secili:
                self.tablo.selectRow(i)

    def _secili_mac(self):
        satir = self.tablo.currentRow()
        if satir < 0:
            return None
        it = self.tablo.item(satir, 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _yeniden_adlandir(self):
        mac = self._secili_mac()
        if not mac:
            return
        kayit = next((c for c in self.depo.hepsi() if c["mac"] == mac), None)
        if not kayit:
            return
        mevcut = kayit["ad"] or kayit["host"] or ""
        ad, tamam = QInputDialog.getText(
            self, "Cihazı yeniden adlandır",
            f"{mac}\nBu cihaz için görünen ad:", text=mevcut)
        if tamam:
            self.depo.isim_ata(mac, ad)
            self._tablo_doldur(self.depo.hepsi())

    # ------------------------------------------------------------ pencere
    def _goster(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def showEvent(self, e):
        super().showEvent(e)

    def closeEvent(self, e):
        if self.tray is not None and not self._cikiyor:
            e.ignore()
            self.hide()
            return
        self.cik()

    def cik(self):
        if self._cikiyor:
            return
        self._cikiyor = True
        self._zaman.stop()
        if self._thread is not None:
            self._thread.wait(6000)
        self.depo.kapat()
        if self.tray is not None:
            self.tray.hide()
        QApplication.quit()


class Uygulama:
    def __init__(self, tray_modu, tray_var=True):
        self.depo = cihaz.CihazDepo(os.path.join(
            sistem.veri_klasoru(), "cihazlar.db"))
        self.depo.temizle()
        self.pencere = YoneticiPenceresi(self.depo, tray_var)
        self._sunucu = sistem.sunucu_baslat(self.pencere._goster)
        if not tray_modu or not tray_var:
            self.pencere.show()


def main():
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "Pinger.Manager")
        except Exception:
            pass
    qapp = QApplication(sys.argv)
    qapp.setApplicationName("Pinger for Manager")
    qapp.setQuitOnLastWindowClosed(False)
    if sistem.onceki_kopyayi_uyar():
        return 0
    tray_var = QSystemTrayIcon.isSystemTrayAvailable()
    uyg = Uygulama("--tray" in sys.argv, tray_var)  # noqa: F841
    return qapp.exec()


if __name__ == "__main__":
    sys.exit(main())
