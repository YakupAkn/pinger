"""Pinger ana penceresi."""
import time

from PySide6.QtCore import (QEasingCurve, QEvent, QPointF, QPropertyAnimation,
                            QRectF, Qt, QTimer, QVariantAnimation, Signal)
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QIcon,
                           QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QScrollArea, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

import ag
import tema
from detay import AgDetayi, KesintiDetayi
from filtre import FiltreCubugu, SIRA_AG, SIRA_KESINTI
from tema import alfali, font
from widgets import (AgListesi, Grafik, HedefListesi, Kart, KapatDugme, KesintiListesi,
                     Logo, MetinDugme, Rozet, Segment)

KAYDIRMA_QSS = """
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px 0; }
QScrollBar::handle:vertical { background: rgba(255,255,255,0.13);
    border-radius: 3px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: rgba(255,255,255,0.24); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""


def etiket(metin, piksel, renk, agirlik=QFont.Weight.Normal, aralik=0.0):
    l = QLabel(metin)
    l.setFont(font(piksel, agirlik, aralik))
    l.setStyleSheet(f"color: {renk.name()}; background: transparent;")
    return l


def renk_ata(l, renk):
    l.setStyleSheet(f"color: {renk.name()}; background: transparent;")


class Pencere(QWidget):
    rapor_istendi = Signal()
    ayarlar_istendi = Signal()
    cikis_istendi = Signal()   # sistem tepsisi yoksa pencereyi kapatmak = çıkış
    M = 24            # gölge payı
    GENISLIK = 1000
    YUKSEKLIK = 860          # tercih edilen yükseklik (küçük ekranda kısılır)
    EKRAN_PAYI = 30          # görev çubuğu / kenar boşluğu payı
    GRAFIK_MAKS = 170        # grafik en fazla bu kadar uzar; kalan alan listelerin
    LISTE_MIN = 96           # liste alanı ne kadar sıkışırsa sıkışsın en az ~2 satır

    def __init__(self, depo):
        super().__init__()
        self.depo = depo
        self.son_pasif = 0.0
        self.tray_yok = False
        self._d = {"tur": "olculuyor", "ms": None, "hedefler": [], "kesinti_bas": None}
        self._golge = None
        self._glow = QColor(tema.GRI)
        self._glow_hedef = QColor(tema.GRI)
        self._ilk_gosterim = True
        self._sayi_deger = None
        self._ozel_grafik = None

        self.setWindowTitle("Pinger")
        self.setWindowIcon(QIcon(tema.logo_pixmap(256)))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        ekran = QGuiApplication.primaryScreen().availableGeometry()
        self.setFixedSize(self.GENISLIK,
                          min(self.YUKSEKLIK, ekran.height() - self.EKRAN_PAYI))

        self._kur()

        # animasyonlar ve zamanlayıcılar
        self._glow_anim = QVariantAnimation(self)
        self._glow_anim.setDuration(700)
        self._glow_anim.valueChanged.connect(self._glow_adim)
        self._acilis = QPropertyAnimation(self, b"windowOpacity", self)
        self._acilis.setDuration(190)
        self._acilis.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sayi_anim = QVariantAnimation(self)
        self._sayi_anim.setDuration(450)
        self._sayi_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._sayi_anim.valueChanged.connect(self._sayi_adim)
        self._tik = QTimer(self)
        self._tik.setInterval(33)
        self._tik.timeout.connect(self._nabiz_tik)
        self._saniye = QTimer(self)
        self._saniye.setInterval(1000)
        self._saniye.timeout.connect(self._saniye_tik)

    # ------------------------------------------------------------ arayüz
    def _kur(self):
        M = self.M
        kok = QVBoxLayout(self)
        kok.setContentsMargins(M + 30, M + 16, M + 30, M + 22)
        kok.setSpacing(0)

        # başlık çubuğu
        ust = QHBoxLayout()
        ust.setSpacing(10)
        orta = Qt.AlignmentFlag.AlignVCenter
        ust.addWidget(Logo(), 0, orta)
        ust.addWidget(etiket("Pinger", 13, tema.SOLUK, QFont.Weight.DemiBold), 0, orta)
        ust.addStretch()
        self.kapat = KapatDugme()
        self.kapat.tiklandi.connect(self._kapat)
        ust.addWidget(self.kapat, 0, orta)
        kok.addLayout(ust)
        kok.addSpacing(8)

        # ana sayfa + açılan detay sayfaları
        self.yigin = QStackedWidget()
        kok.addWidget(self.yigin, 1)
        self._gecmis = []
        self._ana = QWidget()
        ana = QVBoxLayout(self._ana)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(0)
        self.yigin.addWidget(self._ana)

        # durum bloğu
        blok = QHBoxLayout()
        sol = QVBoxLayout()
        sol.setSpacing(0)
        satir = QHBoxLayout()
        satir.setSpacing(8)
        self.rozet = Rozet()
        self.durum_et = etiket("Ölçülüyor", 15, tema.GRI, QFont.Weight.DemiBold)
        self.ag_et = etiket("", 13, tema.SOLUK)
        satir.addWidget(self.rozet)
        satir.addWidget(self.durum_et)
        satir.addSpacing(6)
        satir.addWidget(self.ag_et)
        satir.addStretch()
        sol.addLayout(satir)

        sayi_satir = QHBoxLayout()
        sayi_satir.setSpacing(8)
        self.sayi = etiket("—", 68, tema.METIN, QFont.Weight.Light)
        self.birim = etiket("ms", 20, tema.SOLUK)
        self.birim.setContentsMargins(0, 0, 0, 16)
        sayi_satir.addWidget(self.sayi)
        sayi_satir.addWidget(self.birim, 0, Qt.AlignmentFlag.AlignBottom)
        sayi_satir.addStretch()
        sol.addLayout(sayi_satir)
        self.aciklama = etiket("İlk ölçüm yapılıyor…", 13, tema.SOLUK)
        sol.addWidget(self.aciklama)
        blok.addLayout(sol)
        blok.addStretch()
        self.hedefler = HedefListesi()
        blok.addWidget(self.hedefler, 0, Qt.AlignmentFlag.AlignVCenter)
        ana.addLayout(blok)
        ana.addSpacing(16)

        # grafik başlığı
        bas = QHBoxLayout()
        bas.setSpacing(10)
        bas.addWidget(etiket("Gecikme", 14, tema.METIN, QFont.Weight.DemiBold), 0, orta)
        self.grafik_ozel_et = etiket("", 12, tema.UYARI)
        self.grafik_ozel_et.hide()
        bas.addWidget(self.grafik_ozel_et, 0, orta)
        self.grafik_ozel_kapat = MetinDugme("Tümüne dön")
        self.grafik_ozel_kapat.tiklandi.connect(self._grafik_ozel_kapat)
        self.grafik_ozel_kapat.hide()
        bas.addWidget(self.grafik_ozel_kapat, 0, orta)
        bas.addStretch()
        self.segment = Segment(["5 dk", "1 sa", "24 sa"])
        self.segment.secildi.connect(self._segment_degisti)
        bas.addWidget(self.segment, 0, orta)
        ana.addLayout(bas)
        ana.addSpacing(8)
        self.grafik = Grafik()
        self.grafik.setMaximumHeight(self.GRAFIK_MAKS)
        self.grafik.setMinimumHeight(max(self.grafik.minimumHeight(), 110))
        ana.addWidget(self.grafik, 1)
        ana.addSpacing(14)

        # istatistik kartları
        kartlar = QHBoxLayout()
        kartlar.setSpacing(12)
        self.k_ort = Kart("ORTALAMA")
        self.k_dal = Kart("DALGALANMA")
        self.k_kayip = Kart("PAKET KAYBI")
        self.k_kes = Kart("KESİNTİ SÜRESİ")
        self.k_hiz = Kart("İNDİRME HIZI")
        for k in (self.k_ort, self.k_dal, self.k_kayip, self.k_kes, self.k_hiz):
            kartlar.addWidget(k)
        ana.addLayout(kartlar)
        ana.addSpacing(18)

        # kesintiler / ağlar
        kb = QHBoxLayout()
        kb.setSpacing(10)
        self.alt_segment = Segment(["Kesintiler", "Ağlar"], gen=88)
        self.alt_segment.secildi.connect(self._alt_degisti)
        kb.addWidget(self.alt_segment, 0, orta)
        self.kes_sayi = etiket("", 12, tema.SILIK)
        kb.addWidget(self.kes_sayi, 0, orta)
        kb.addStretch()
        self.rapor = MetinDugme("Rapor oluştur")
        self.rapor.tiklandi.connect(self.rapor_istendi)
        kb.addWidget(self.rapor, 0, orta)
        self.ayarlar = MetinDugme("Ayarlar")
        self.ayarlar.tiklandi.connect(self.ayarlar_istendi)
        kb.addWidget(self.ayarlar, 0, orta)
        ana.addLayout(kb)
        ana.addSpacing(8)

        self.filtre = FiltreCubugu()
        self.filtre.degisti.connect(self.veri_yenile)
        self.filtre.setSizePolicy(QSizePolicy.Policy.Preferred,
                                  QSizePolicy.Policy.Maximum)
        ana.addWidget(self.filtre)
        ana.addSpacing(8)

        self.liste = KesintiListesi()
        self.liste.secildi.connect(self._kesinti_secildi)
        self.ag_liste = AgListesi()
        self.ag_liste.secildi.connect(self._ag_secildi)
        self.alan = self._kaydirma(self.liste)
        self.ag_alan = self._kaydirma(self.ag_liste)
        self.ag_alan.hide()
        # aynı anda yalnızca biri görünür; gizli olan yer kaplamaz, bu yüzden
        # ikisi de stretch=1 ile aynı esnek alanı paylaşır
        ana.addWidget(self.alan, 1)
        ana.addWidget(self.ag_alan, 1)

    def _kaydirma(self, icerik):
        alan = QScrollArea()
        alan.setWidgetResizable(True)
        alan.setFrameShape(QScrollArea.Shape.NoFrame)
        alan.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        alan.setStyleSheet(KAYDIRMA_QSS)
        alan.viewport().setAutoFillBackground(False)
        alan.viewport().setStyleSheet("background: transparent;")
        alan.setWidget(icerik)
        alan.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        alan.setMinimumHeight(self.LISTE_MIN)
        return alan

    def _alt_degisti(self, i):
        self.filtre.sira.secenekleri_ata(SIRA_AG if i == 1 else SIRA_KESINTI)
        self.alan.setVisible(i == 0)
        self.ag_alan.setVisible(i == 1)
        self.veri_yenile()

    # ------------------------------------------------------------ detaylar
    def _detay_ac(self, sayfa):
        self.yigin.addWidget(sayfa)
        self._gecmis.append(sayfa)
        self.yigin.setCurrentWidget(sayfa)

    def _geri(self):
        if not self._gecmis:
            return
        sayfa = self._gecmis.pop()
        self.yigin.removeWidget(sayfa)
        sayfa.deleteLater()
        self.yigin.setCurrentWidget(self._gecmis[-1] if self._gecmis else self._ana)
        self.veri_yenile()

    def _ana_sayfa(self):
        while self._gecmis:
            sayfa = self._gecmis.pop()
            self.yigin.removeWidget(sayfa)
            sayfa.deleteLater()
        self.yigin.setCurrentWidget(self._ana)

    def _ag_detay_ac(self, ssid):
        if not ssid:
            return
        sayfa = AgDetayi(ssid, self.depo)
        sayfa.geri_istendi.connect(self._geri)
        sayfa.kesinti_secildi.connect(self._kesinti_detay_ac)
        self._detay_ac(sayfa)

    def _kesinti_detay_ac(self, k):
        sayfa = KesintiDetayi(dict(k), self.depo)
        sayfa.geri_istendi.connect(self._geri)
        sayfa.ag_secildi.connect(self._ag_detay_ac)
        sayfa.grafik_istendi.connect(self._grafikte_goster)
        self._detay_ac(sayfa)

    def _ag_secildi(self, satir):
        self._ag_detay_ac(satir.get("ag"))

    def _kesinti_secildi(self, k):
        self._kesinti_detay_ac(k)

    def ag_goster(self, ssid):
        """Tepsi menüsünden bir ağın detayını açar."""
        self.goster()
        self._ag_detay_ac(ssid)

    def kesinti_goster(self, k):
        """Bildirime tıklanınca kesinti detayını açar."""
        self.goster()
        self._kesinti_detay_ac(dict(k))

    def aglar_goster(self):
        """Ana pencereyi Ağlar sekmesinde açar."""
        self.goster()
        self._ana_sayfa()
        self.alt_segment.sec(1)

    def _segment_degisti(self, _):
        self._ozel_grafik = None
        self._grafik_ozel_guncelle()
        self.veri_yenile()

    def _grafik_ozel_kapat(self):
        self._ozel_grafik = None
        self._grafik_ozel_guncelle()
        self.veri_yenile()

    def _grafik_ozel_guncelle(self):
        var = self._ozel_grafik is not None
        self.grafik_ozel_et.setVisible(var)
        self.grafik_ozel_kapat.setVisible(var)
        if var:
            self.grafik_ozel_et.setText(
                f"Kesinti görünümü · {tema.zaman_metni(self._ozel_grafik[0])}")

    def _grafikte_goster(self, k):
        self._ozel_grafik = (k["bas"], k["bit"] if k["bit"] is not None
                             else int(time.time()))
        self._ana_sayfa()
        self._grafik_ozel_guncelle()
        self.veri_yenile()

    # ------------------------------------------------------------ çizim
    def _golge_olustur(self):
        dpr = self.devicePixelRatioF()
        px = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        px.setDevicePixelRatio(dpr)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        kutu = QRectF(self.M, self.M, self.width() - 2 * self.M, self.height() - 2 * self.M)
        for i in range(self.M - 2, 0, -1):
            p.setBrush(QColor(0, 0, 0, 7))
            p.drawRoundedRect(kutu.adjusted(-i, -i + 6, i, i + 6), 18 + i, 18 + i)
        p.end()
        return px

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._golge is None:
            self._golge = self._golge_olustur()
        p.drawPixmap(0, 0, self._golge)
        kutu = QRectF(self.M, self.M, self.width() - 2 * self.M, self.height() - 2 * self.M)
        yol = QPainterPath()
        yol.addRoundedRect(kutu, 18, 18)
        g = QLinearGradient(kutu.topLeft(), kutu.bottomLeft())
        g.setColorAt(0, tema.ZEMIN_UST)
        g.setColorAt(1, tema.ZEMIN_ALT)
        p.fillPath(yol, g)
        p.save()
        p.setClipPath(yol)
        rg = QRadialGradient(QPointF(kutu.left() + 200, kutu.top() + 90), 480)
        rg.setColorAt(0, alfali(self._glow, 13))
        rg.setColorAt(1, alfali(self._glow, 0))
        p.fillRect(kutu, rg)
        p.restore()
        p.setPen(QPen(tema.KENAR, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(kutu.adjusted(0.5, 0.5, -0.5, -0.5), 18, 18)

    def _glow_adim(self, v):
        self._glow = QColor(v)
        self.update()

    # ------------------------------------------------------------ olaylar
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() < self.M + 190:
            h = self.windowHandle()
            if h:
                h.startSystemMove()
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            if self._gecmis:
                self._geri()
            else:
                self._kapat()
        else:
            super().keyPressEvent(e)

    def _kapat(self):
        if self.tray_yok:
            self.cikis_istendi.emit()
        else:
            self.hide()

    def closeEvent(self, e):
        e.ignore()
        self._kapat()

    def changeEvent(self, e):
        if e.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.son_pasif = time.monotonic()
        super().changeEvent(e)

    def showEvent(self, e):
        self._tik.start()
        self._saniye.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._tik.stop()
        self._saniye.stop()
        super().hideEvent(e)

    def _nabiz_tik(self):
        faz = (time.monotonic() % 2.0) / 2.0
        self.rozet.faz_ata(faz)
        self.grafik.faz_ata(faz)

    def _saniye_tik(self):
        self._aciklama_yenile()
        self.liste.update()
        if self._gecmis:
            sayfa = self._gecmis[-1]
            tik = getattr(sayfa, "tik", None)
            if tik:
                tik()

    # ------------------------------------------------------------ dış API
    def goster(self):
        if not self.isVisible():
            self._ana_sayfa()
            self._ozel_grafik = None
            self._grafik_ozel_guncelle()
        self.veri_yenile()
        if not self.isVisible():
            if self._ilk_gosterim:
                ekran = QGuiApplication.primaryScreen().availableGeometry()
                self.move(ekran.center().x() - self.width() // 2,
                          ekran.center().y() - self.height() // 2)
                self._ilk_gosterim = False
            self.setWindowOpacity(0.0)
            self.show()
            self._acilis.stop()
            self._acilis.setStartValue(0.0)
            self._acilis.setEndValue(1.0)
            self._acilis.start()
        self.raise_()
        self.activateWindow()

    def guncelle(self, d):
        self._d = d
        tur = d["tur"]
        renk = tema.DURUM_RENK[tur]
        nabiz = tur in ("iyi", "yavas")
        self.rozet.ata(renk, nabiz)
        self.grafik.nabiz = nabiz
        self.durum_et.setText(tema.DURUM_BASLIK[tur])
        renk_ata(self.durum_et, renk)
        if QColor(renk) != self._glow_hedef:
            self._glow_hedef = QColor(renk)
            self._glow_anim.stop()
            self._glow_anim.setStartValue(QColor(self._glow))
            self._glow_anim.setEndValue(QColor(renk))
            self._glow_anim.start()

        ms = d.get("ms")
        if ms is None:
            self._sayi_anim.stop()
            self._sayi_deger = None
            self.sayi.setText("—")
            renk_ata(self.sayi, tema.SILIK)
        else:
            renk_ata(self.sayi, tema.METIN)
            if self._sayi_deger is None or not self.isVisible():
                self._sayi_deger = float(ms)
                self.sayi.setText(f"{ms:.0f}")
            else:
                self._sayi_anim.stop()
                self._sayi_anim.setStartValue(float(self._sayi_deger))
                self._sayi_anim.setEndValue(float(ms))
                self._sayi_anim.start()
        self.birim.setVisible(ms is not None)
        self.hedefler.ata(d.get("hedefler", []))
        self._ag_etiketi(d)
        self._aciklama_yenile()
        if self.isVisible():
            self.veri_yenile()

    def _ag_etiketi(self, d):
        ag, puan = d.get("ag"), d.get("puan")
        if d.get("wifi_yok"):
            self.ag_et.setText("· Wi-Fi bağlı değil" + (f" (son ağ: {ag})" if ag else ""))
            renk_ata(self.ag_et, tema.KOTU)
        elif ag and puan is not None:
            self.ag_et.setText(f"· {ag}  {tema.puan_metni(puan)}/10")
            renk_ata(self.ag_et, tema.puan_rengi(puan))
        elif ag:
            self.ag_et.setText(f"· {ag}")
            renk_ata(self.ag_et, tema.SOLUK)
        else:
            self.ag_et.setText("")

    def _sayi_adim(self, v):
        self._sayi_deger = float(v)
        self.sayi.setText(f"{float(v):.0f}")

    def _aciklama_yenile(self):
        d, tur = self._d, self._d["tur"]
        bas = d.get("kesinti_bas")
        sure = tema.sure_metni(time.time() - bas) if bas else ""
        metin = {
            "iyi": "Bağlantın sorunsuz çalışıyor.",
            "yavas": "Gecikme normalden yüksek.",
            "kararsiz": "Bazı ölçümler yanıtsız kaldı, izleniyor.",
            "kesinti": f"{sure} süredir internet erişimi yok.",
            "yerel": f"Modeme ulaşılamıyor · {sure}",
            "wifi": f"Wi-Fi bağlantısı yok · {sure} süredir kopuk.",
            "duraklatildi": "Ölçüm duraklatıldı. Devam etmek için tepsi simgesine sağ tıkla.",
            "olculuyor": "İlk ölçüm yapılıyor…",
        }[tur]
        self.aciklama.setText(metin)

    def hiz_goster(self, deger, birim, aralik, renk=None):
        """Ana ekrandaki indirme hızı kartını günceller (main tarafından)."""
        self.k_hiz.aralik_ata(aralik)
        self.k_hiz.ata(deger, birim, renk)

    def veri_yenile(self):
        sn = (300, 3600, 86400)[self.segment.secili]
        etiket_ = ("son 5 dk", "son 1 sa", "son 24 sa")[self.segment.secili]
        son = self.depo.son_zaman() or int(time.time())
        kesintiler = self.depo.kesintiler(100)
        if self._ozel_grafik is not None:
            bas, bit = self._ozel_grafik
            bit = int(bit)
            sure = max(30, bit - bas)
            pay = max(90, min(1800, sure))
            t1 = bit + pay
            sn_g = max(1, t1 - (bas - pay))
            kova_g = max(3, int(sn_g / 120))
            self.grafik.veri_ata(sn_g, kova_g,
                                 self.depo.kovalar(sn_g, kova_g, t1),
                                 [(bas, bit)], t1)
        else:
            kova = max(1, sn // 300)
            t0 = son - sn
            bantlar = []
            for k in kesintiler:
                bit = k["bit"] if k["bit"] is not None else son
                if bit >= t0 and k["bas"] <= son:
                    bantlar.append((k["bas"], bit))
            self.grafik.veri_ata(sn, kova, self.depo.kovalar(sn, kova, son),
                                 bantlar, son)

        ist = self.depo.istatistik(sn, son)
        for k in (self.k_ort, self.k_dal, self.k_kayip, self.k_kes):
            k.aralik_ata(etiket_)
        if ist["ort"] is None:
            self.k_ort.ata("—", "")
        else:
            self.k_ort.ata(f"{ist['ort']:.0f}", "ms")
        j = ist["jitter"]
        self.k_dal.ata("—" if j is None else (f"{j:.1f}" if j < 10 else f"{j:.0f}"),
                       "" if j is None else "ms")
        kp = ist["kayip"]
        if kp is None:
            self.k_kayip.ata("—", "")
        else:
            renk = tema.KOTU if kp > 10 else tema.UYARI if kp > 2 else tema.METIN
            self.k_kayip.ata("0" if kp == 0 else f"{kp:.1f}", "%", renk)
        ks = ist["kesinti_sn"]
        if ks <= 0:
            self.k_kes.ata("Yok", "", tema.IYI)
        else:
            self.k_kes.ata(tema.sure_metni(ks), "", tema.KOTU if ks >= 60 else tema.UYARI)

        goster = self.filtre.kesintileri(kesintiler)
        if self.filtre.etkin:
            self.liste.bos_ata("Filtreye uyan kesinti yok",
                               "Arama veya filtreleri değiştirmeyi dene.")
            self.kes_sayi.setText(f"{len(goster)} / {len(kesintiler)} kayıt")
        else:
            self.liste.bos_ata("Kayıtlı kesinti yok",
                               "Pinger arka planda izlemeye devam ediyor.")
            self.kes_sayi.setText(f"{len(kesintiler)} kayıt" if kesintiler else "")
        self.liste.ata(goster)
        self._ag_listesi_yenile()

    def _ag_listesi_yenile(self):
        aktif = self.depo.simdiki_ag
        acik = self.depo.acik_kesinti_bilgisi()
        trendler = self.depo.ag_trendleri()
        satirlar = []
        for ssid, a in self.depo.ag_sayaclari().items():
            ac = acik[1] if acik and acik[0] == ssid else 0
            satirlar.append({"ag": ssid, "ozet": ag.ozet(a, ac), "aktif": ssid == aktif,
                             "son": a["son"] or 0,
                             "trend": trendler.get(ssid, [])})
        toplam = len(satirlar)
        neden = self.filtre.neden.veri
        kesintiler = self.depo.kesintiler(100000) if neden != "hepsi" else []
        satirlar = self.filtre.aglari(satirlar, kesintiler)
        self.ag_liste.bos_ata("Filtreye uyan ağ yok" if self.filtre.etkin
                              else "Henüz ağ verisi yok")
        self.ag_liste.ata(satirlar)
        if self.alt_segment.secili == 1:
            if self.filtre.etkin:
                self.kes_sayi.setText(f"{len(satirlar)} / {toplam} ağ")
            else:
                self.kes_sayi.setText(f"{toplam} ağ" if toplam else "")
