"""Pinger - tepsi simgeli ağ gecikme ve kesinti izleyici."""
import ctypes
import os
import sys
import time

from PySide6.QtCore import QPointF, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QFileDialog, QMenu, QMessageBox,
                               QSystemTrayIcon)

import ag
import hiz
import rapor
import sistem
import tema
from ayarlar_ui import AyarlarPenceresi
from depo import Depo
from olcum import HEDEFLER, Olcucu
from guncelle_ui import GuncellemeYoneticisi
from pencere import Pencere

MENU_QSS = """
QMenu { background: #161B23; border: 1px solid #2A313C; border-radius: 12px;
        padding: 6px; color: #E7ECF3; font-family: "Segoe UI Variable Text","Segoe UI","Inter","Noto Sans","DejaVu Sans"; font-size: 13px; }
QMenu::item { padding: 8px 26px 8px 16px; border-radius: 7px; }
QMenu::item:selected { background: #232B37; }
QMenu::separator { height: 1px; background: #2A313C; margin: 6px 8px; }
"""


def tepsi_ikonu(renk):
    px = QPixmap(64, 64)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    c = QPointF(32, 32)
    p.setBrush(tema.alfali(renk, 70))
    p.drawEllipse(c, 30, 30)
    p.setBrush(QColor(10, 13, 18, 240))
    p.drawEllipse(c, 24, 24)
    p.setBrush(renk)
    p.drawEllipse(c, 19.5, 19.5)
    p.end()
    return QIcon(px)


class Uygulama:
    def __init__(self, tray_modu, tray_var=True):
        self.depo = Depo(os.path.join(sistem.veri_klasoru(), "pinger.db"))
        self.depo.temizle()
        self.ag_klasoru = os.path.join(sistem.veri_klasoru(), "aglar")
        self._ag_yazdi = 0.0
        self._ag_yazilan = None
        self.pencere = Pencere(self.depo)
        self.pencere.rapor_istendi.connect(self.rapor_kaydet)
        self.pencere.ayarlar_istendi.connect(self.ayarlar_goster)
        self.pencere.tray_yok = not tray_var
        self.pencere.cikis_istendi.connect(self.cik)
        self.duraklatildi = False
        self.ayar = hiz.ayarlar()
        self._hiz_thread = None
        self._ayarlar_ui = None
        self.durum = {"tur": "olculuyor", "ms": None, "hedefler": [], "kesinti_bas": None,
                      "ag": None, "puan": None}
        self._ikonlar = {t: tepsi_ikonu(r) for t, r in tema.DURUM_RENK.items()}

        self.tray = QSystemTrayIcon(self._ikonlar["olculuyor"])
        self.tray.setToolTip("Pinger")
        self.menu = QMenu()
        self.menu.setWindowFlags(self.menu.windowFlags()
                                 | Qt.WindowType.FramelessWindowHint
                                 | Qt.WindowType.NoDropShadowWindowHint)
        self.menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.menu.setStyleSheet(MENU_QSS)
        self.a_ac = self._eylem("Pinger'ı aç", self.pencere.goster)
        self.a_dur = self._eylem("Duraklat", self.duraklat_degistir)
        self._eylem("Raporu dışa aktar…", self.rapor_kaydet)
        self.ag_menu = QMenu("Ağ puanları", self.menu)
        self.menu.addMenu(self.ag_menu)
        self.a_ozet = self._eylem("Haftalık özeti göster", self.haftalik_ozet_goster)
        self.a_ozet_bildirim = self._eylem("Haftalık özet bildirimi",
                                           self.ozet_bildirim_degistir)
        self.a_ozet_bildirim.setCheckable(True)
        self._eylem("Ağ dosyalarını aç", self.ag_klasorunu_ac)
        self._eylem("Ayarlar…", self.ayarlar_goster)
        self.a_guncelleme = self._eylem("Güncelleme var", lambda: None)
        self._eylem("Güncellemeleri denetle", lambda: self.guncelleme.kontrol(elle=True))
        self.a_basla = self._eylem("Windows başlangıcına ekle", self.baslangic_degistir)
        self.menu.addSeparator()
        self._eylem("Çıkış", self.cik)
        self.menu.aboutToShow.connect(self._menu_yenile)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._tepsi_tikla)
        self.tray.messageClicked.connect(self._bildirim_tiklandi)
        self._bildirim_hedef = None
        self._bildirim_zaman = 0.0
        self.tray.show()

        self.guncelleme = GuncellemeYoneticisi(self.tray, self.a_guncelleme, self.cik)
        self._sunucu = sistem.sunucu_baslat(self.pencere.goster)
        self._durum_uygula()

        self.olcucu = Olcucu()
        self.olcucu.yeni_olcum.connect(self.olcum_geldi)
        self.olcucu.start()

        self._ozet_tik = QTimer()
        self._ozet_tik.setInterval(30 * 60 * 1000)
        self._ozet_tik.timeout.connect(self._haftalik_ozet_kontrol)
        self._ozet_tik.start()
        QTimer.singleShot(5000, self._haftalik_ozet_kontrol)

        self._hiz_tik = QTimer()
        self._hiz_tik.setInterval(60 * 1000)
        self._hiz_tik.timeout.connect(self._hiz_kontrol)
        self._hiz_tik.start()
        self._pasif_tik = QTimer()
        self._pasif_tik.setInterval(3000)
        self._pasif_tik.timeout.connect(self._pasif_guncelle)
        self._pasif_tik.start()
        self._hiz_goster()
        QTimer.singleShot(20000, self._hiz_kontrol)

        if not tray_modu or not tray_var:
            self.pencere.goster()

    def _eylem(self, metin, islev):
        a = QAction(metin, self.menu)
        a.triggered.connect(lambda _=False: islev())
        self.menu.addAction(a)
        return a

    def _menu_yenile(self):
        self.a_dur.setText("Devam et" if self.duraklatildi else "Duraklat")
        self.a_basla.setText("Windows başlangıcından kaldır" if sistem.baslangicta_mi()
                             else "Windows başlangıcına ekle")
        self.a_ozet_bildirim.setChecked(
            sistem.ayar_oku().get("haftalik_ozet", True))
        self._ag_menusu_yenile()

    def _ag_menusu_yenile(self):
        self.ag_menu.clear()
        acik = self.depo.acik_kesinti_bilgisi()
        satirlar = []
        for ssid, a in self.depo.ag_sayaclari().items():
            ac = acik[1] if acik and acik[0] == ssid else 0
            satirlar.append((ssid, ag.ozet(a, ac)))
        satirlar.sort(key=lambda x: -x[1]["puan"])
        if not satirlar:
            self.ag_menu.addAction("Henüz ağ verisi yok").setEnabled(False)
            return
        for ssid, o in satirlar[:8]:
            eylem = self.ag_menu.addAction(
                f"{ssid}   {tema.puan_metni(o['puan'])}/10")
            eylem.triggered.connect(
                lambda _=False, s=ssid: self.pencere.ag_goster(s))
        if len(satirlar) > 8:
            self.ag_menu.addSeparator()
            self.ag_menu.addAction("Tüm ağları göster…").triggered.connect(
                lambda _=False: self.pencere.aglar_goster())

    def _bildirim_tiklandi(self):
        """Son kesinti bildirimine tıklanınca ilgili detayı açar."""
        hedef = self._bildirim_hedef
        if not hedef or time.monotonic() - self._bildirim_zaman > 20:
            return
        self._bildirim_hedef = None
        self.pencere.kesinti_goster(hedef)

    # ------------------------------------------------------------ haftalık özet
    def _haftalik_ozet_kontrol(self):
        """Haftada bir (pazartesi 09:00 sonrası) özet bildirimi gösterir."""
        simdi = time.time()
        lt = time.localtime(simdi)
        pazartesi = (simdi - (lt.tm_wday * 86400 + lt.tm_hour * 3600
                              + lt.tm_min * 60 + lt.tm_sec) + 9 * 3600)
        if simdi < pazartesi:
            return
        anahtar = time.strftime("%Y-%m-%d", time.localtime(pazartesi))
        ayar = sistem.ayar_oku()
        if ayar.get("son_haftalik_ozet") == anahtar:
            return
        if not ayar.get("haftalik_ozet", True):
            return
        m = rapor.haftalik_ozet_metni(self.depo)
        self.tray.showMessage(m["baslik"], m["kisa"],
                              QSystemTrayIcon.MessageIcon.Information, 10000)
        sistem.ayar_yaz(son_haftalik_ozet=anahtar)

    def haftalik_ozet_goster(self):
        m = rapor.haftalik_ozet_metni(self.depo)
        kutu = QMessageBox(self.pencere if self.pencere.isVisible() else None)
        kutu.setWindowTitle("Pinger · Haftalık özet")
        kutu.setIcon(QMessageBox.Icon.Information)
        kutu.setText(m["kisa"])
        kutu.setDetailedText(m["uzun"])
        kutu.exec()

    def ozet_bildirim_degistir(self):
        ayar = sistem.ayar_oku()
        sistem.ayar_yaz(haftalik_ozet=not ayar.get("haftalik_ozet", True))

    # ------------------------------------------------------------ ölçüm akışı
    def olcum_geldi(self, o):
        if self.duraklatildi:
            return
        olaylar = self.depo.ekle(o)
        ms = o["ms"]
        if ms is not None:
            tur = "iyi" if ms < tema.ESIK_YAVAS else "yavas"
        elif self.depo.acik_baslangic() is not None:
            neden = self.depo.acik_neden()
            tur = neden if neden in ("yerel", "wifi") else "kesinti"
        else:
            tur = "kararsiz"
        h = [("Ağ geçidi", o["gw"], "normal" if o["gw_var"] else "bilinmiyor")]
        h += [(ad, o["hedefler"].get(ad), "normal") for ad, _, _ in HEDEFLER]
        self.durum = {"tur": tur, "ms": ms, "hedefler": h,
                      "kesinti_bas": self.depo.acik_baslangic(),
                      "ag": o["ag"], "wifi_yok": bool(o.get("wifi_kopuk")),
                      "puan": self._ag_puani(o["ag"])}
        self._durum_uygula()
        self._ag_dosyalarini_yaz(o["ag"])
        for ad, veri in olaylar:
            if ad in ("basladi", "bitti"):
                kayit = self.depo.kesintiler(1)
                if kayit:
                    self._bildirim_hedef = kayit[0]
                    self._bildirim_zaman = time.monotonic()
            if ad == "basladi" and veri["neden"] == "wifi":
                self.tray.showMessage(
                    "Wi-Fi bağlantısı koptu",
                    "Cihaz bir Wi-Fi ağına bağlı değil.",
                    QSystemTrayIcon.MessageIcon.Warning, 6000)
            elif ad == "bitti":
                baslik = ("Wi-Fi geri geldi" if veri["neden"] == "wifi"
                          else "Bağlantı geri geldi")
                self.tray.showMessage(
                    baslik,
                    f"Kesinti {tema.sure_metni(veri['sure'])} sürdü.",
                    QSystemTrayIcon.MessageIcon.Information, 6000)

    def _ag_puani(self, ssid):
        a = self.depo.ag_sayaclari().get(ssid) if ssid else None
        if not a:
            return None
        acik = self.depo.acik_kesinti_bilgisi()
        acik_sn = acik[1] if acik and acik[0] == ssid else 0
        return ag.ozet(a, acik_sn)["puan"]

    def _ag_dosyalarini_yaz(self, ssid, zorla=False):
        """Ağ dosyalarını en fazla 30 sn'de bir (ağ değişince hemen) günceller."""
        simdi = time.monotonic()
        if not zorla and ssid == self._ag_yazilan and simdi - self._ag_yazdi < 30:
            return
        self._ag_yazdi, self._ag_yazilan = simdi, ssid
        try:
            ag.yaz(self.ag_klasoru, self.depo)
        except OSError:
            pass

    def ag_klasorunu_ac(self):
        self._ag_dosyalarini_yaz(self.depo.simdiki_ag, zorla=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.ag_klasoru))

    def _durum_uygula(self):
        d = self.durum
        self.pencere.guncelle(d)
        self.tray.setIcon(self._ikonlar[d["tur"]])
        baslik = tema.DURUM_BASLIK[d["tur"]]
        self.tray.setToolTip(f"Pinger · {d['ms']:.0f} ms" if d["ms"] is not None
                             else f"Pinger · {baslik}")

    # ------------------------------------------------------------ eylemler
    def _tepsi_tikla(self, neden):
        if neden != QSystemTrayIcon.ActivationReason.Trigger:
            return
        p = self.pencere
        if p.isVisible() and (p.isActiveWindow() or time.monotonic() - p.son_pasif < 0.35):
            p.hide()
        else:
            p.goster()

    def duraklat_degistir(self):
        self.duraklatildi = not self.duraklatildi
        self.olcucu.duraklat(self.duraklatildi)
        self.depo.kes()
        self.durum = {"tur": "duraklatildi" if self.duraklatildi else "olculuyor",
                      "ms": None, "hedefler": [], "kesinti_bas": None,
                      "ag": None, "puan": None}
        if self.duraklatildi:
            self.durum["hedefler"] = [(a, None, "pasif") for a in
                                      ("Ağ geçidi", *[h[0] for h in HEDEFLER])]
        self._durum_uygula()

    def baslangic_degistir(self):
        try:
            sistem.baslangic_ayarla(not sistem.baslangicta_mi())
        except OSError:
            pass

    def rapor_kaydet(self):
        masaustu = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DesktopLocation)
        varsayilan = os.path.join(masaustu or os.path.expanduser("~"),
                                  f"pinger-rapor-{time.strftime('%Y-%m-%d')}.html")
        ebeveyn = self.pencere if self.pencere.isVisible() else None
        yol, _ = QFileDialog.getSaveFileName(ebeveyn, "Raporu kaydet", varsayilan,
                                             "HTML dosyası (*.html)")
        if not yol:
            return
        with open(yol, "w", encoding="utf-8") as f:
            f.write(rapor.olustur(self.depo))
        QDesktopServices.openUrl(QUrl.fromLocalFile(yol))

    # ------------------------------------------------------------ hız testi
    def ayarlar_goster(self):
        if self._ayarlar_ui is None:
            self._ayarlar_ui = AyarlarPenceresi(
                self.depo, self.pencere if self.pencere.isVisible() else None)
            self._ayarlar_ui.degisti.connect(self._ayarlar_degisti)
            self._ayarlar_ui.test_istendi.connect(self.hiz_testi_baslat)
        self._ayarlar_ui.yenile()
        self._ayarlar_ui.test_durumu(self._hiz_thread is not None)
        self._ayarlar_ui.show()
        self._ayarlar_ui.raise_()
        self._ayarlar_ui.activateWindow()

    def _ayarlar_degisti(self):
        self.ayar = hiz.ayarlar()
        if hiz.etkin_tasarruf(self.ayar) and self._hiz_thread is not None:
            self._hiz_thread.iptal()
        self._hiz_goster()
        self._hiz_kontrol()

    def _hiz_kontrol(self):
        """Ayar ve son teste göre yeni bir hız testi başlatır."""
        if self._hiz_thread is not None or self.duraklatildi:
            return
        a = hiz.ayarlar()
        self.ayar = a
        if not a.get("hiz_testi", True) or hiz.etkin_tasarruf(a):
            self._hiz_goster()
            return
        son = self.depo.son_hiz()
        aralik = max(1, int(a.get("hiz_aralik_dk", 15)))
        if son and time.time() - son["ts"] < aralik * 60:
            return
        self.hiz_testi_baslat()

    def hiz_testi_baslat(self):
        if self._hiz_thread is not None:
            return
        a = hiz.ayarlar()
        if not a.get("hiz_testi", True) or hiz.etkin_tasarruf(a):
            self._hiz_goster()
            return
        self._hiz_thread = hiz.HizTesti(int(a.get("hiz_boyut_mb", 5)), 6)
        self._hiz_thread.bitti.connect(self._hiz_bitti)
        self._hiz_thread.finished.connect(self._hiz_thread.deleteLater)
        self._hiz_thread.start()
        self.pencere.hiz_goster("…", "Mbps", "ölçülüyor")
        if self._ayarlar_ui is not None:
            self._ayarlar_ui.test_durumu(True)

    def _hiz_bitti(self, o):
        self._hiz_thread = None
        if o.get("atlandi"):
            self.pencere.hiz_goster("—", "", "test atlandı")
        else:
            self.depo.hiz_ekle(o)
            if o.get("mbps") is None:
                self.pencere.hiz_goster("—", "", "test başarısız", tema.KOTU)
            else:
                self.pencere.hiz_goster(f"{o['mbps']:.1f}", "Mbps",
                                        tema.saat_metni(o["ts"]))
        if self._ayarlar_ui is not None:
            self._ayarlar_ui.yenile()
            self._ayarlar_ui.test_durumu(False)

    def _hiz_goster(self):
        """Kartta son hız testini ya da tasarruf modunda pasif hızı gösterir."""
        a = self.ayar or hiz.ayarlar()
        if hiz.etkin_tasarruf(a):
            self._pasif_guncelle()
            return
        if not a.get("hiz_testi", True):
            self.pencere.hiz_goster("—", "", "kapalı")
            return
        son = self.depo.son_hiz()
        if not son:
            self.pencere.hiz_goster("—", "", "henüz yok")
        elif son.get("hata") and son.get("mbps") is None:
            self.pencere.hiz_goster("—", "", "başarısız", tema.KOTU)
        else:
            self.pencere.hiz_goster(f"{son['mbps']:.1f}", "Mbps",
                                    tema.saat_metni(son["ts"]))

    def _pasif_guncelle(self):
        a = self.ayar or hiz.ayarlar()
        if not hiz.etkin_tasarruf(a):
            return
        h = hiz.pasif_hiz()
        if h is None:
            self.pencere.hiz_goster("—", "", "kullanım")
            return
        deger, birim = hiz.hiz_metni(h)
        renk = tema.UYARI if h > 5 * 1024 * 1024 else None
        self.pencere.hiz_goster(deger, birim, "kullanım", renk)

    def cik(self):
        if getattr(self, "_cikiyor", False):  # quit() closeEvent'i yeniden tetikleyebilir
            return
        self._cikiyor = True
        self._hiz_tik.stop()
        self._pasif_tik.stop()
        if self._hiz_thread is not None:
            self._hiz_thread.iptal()
            self._hiz_thread.wait(4000)
        if self._ayarlar_ui is not None:
            self._ayarlar_ui.close()
        self.olcucu.durdur()
        self.olcucu.wait(4000)
        self.depo.kes()
        self._ag_dosyalarini_yaz(self.depo.simdiki_ag, zorla=True)
        self.depo.kapat()
        self.tray.hide()
        QApplication.quit()


def main():
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Pinger.AgIzleyici")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("Pinger")
    app.setQuitOnLastWindowClosed(False)
    if sistem.onceki_kopyayi_uyar():
        return 0
    # Bazı Linux masaüstlerinde (ör. GNOME) tepsi yoktur: pencere modunda çalış
    tray_var = QSystemTrayIcon.isSystemTrayAvailable()
    if not tray_var and sys.platform == "win32":
        return 1
    uyg = Uygulama("--tray" in sys.argv, tray_var)  # noqa: F841  (referansı tut)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())