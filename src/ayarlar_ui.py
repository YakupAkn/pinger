"""Pinger - ayarlar penceresi (hız testi, aralık, boyut, veri tasarrufu)."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout)

import hiz
import tema
from widgets import Segment

QSS = """
QDialog { background: #121720; color: #E7ECF3; }
QLabel { color: #E7ECF3; background: transparent; }
QLabel#alt { color: #8B95A7; font-size: 12px; }
QLabel#baslik { color: #F3F6FA; font-size: 19px; font-weight: 600; }
QLabel#bolum { color: #5AB4E6; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QCheckBox { color: #E7ECF3; font-size: 13.5px; spacing: 9px; padding: 3px 0; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid #3A4352; background: #171D28; }
QCheckBox::indicator:checked { background: #5AB4E6; border-color: #5AB4E6; }
QCheckBox:disabled { color: #566072; }
QPushButton { background: #1C2431; color: #E7ECF3; border: 1px solid #2E3746;
    border-radius: 9px; padding: 8px 16px; font-size: 13px; }
QPushButton:hover { background: #232D3C; }
QPushButton:disabled { color: #566072; background: #161C26; }
QPushButton#birincil { background: #256D93; border-color: #2F86B4; color: #F3F6FA;
    font-weight: 600; }
QPushButton#birincil:hover { background: #2C7FA9; }
QFrame#cizgi { background: #222A36; max-height: 1px; border: none; }
"""

SATIR_ARALIK = (10, 15, 30)
SATIR_BOYUT = (2, 5, 10)


class AyarlarPenceresi(QDialog):
    degisti = Signal()
    test_istendi = Signal()

    def __init__(self, depo, ebeveyn=None):
        super().__init__(ebeveyn)
        self.depo = depo
        self._hazir = False
        self.setWindowTitle("Pinger · Ayarlar")
        self.setModal(False)
        self.setMinimumWidth(480)
        self.setStyleSheet(QSS)
        self._kur()
        self.yenile()

    def _bolum(self, metin):
        l = QLabel(metin)
        l.setObjectName("bolum")
        return l

    def _cizgi(self):
        f = QFrame()
        f.setObjectName("cizgi")
        f.setFixedHeight(1)
        return f

    def _kur(self):
        kok = QVBoxLayout(self)
        kok.setContentsMargins(26, 22, 26, 20)
        kok.setSpacing(12)

        baslik = QLabel("Ayarlar")
        baslik.setObjectName("baslik")
        kok.addWidget(baslik)

        kok.addWidget(self._bolum("İNDİRME HIZI TESTİ"))
        self.hiz_on = QCheckBox("İndirme hızını ölç")
        self.hiz_on.toggled.connect(self._kaydet)
        kok.addWidget(self.hiz_on)

        aciklama = QLabel(
            "Test, Cloudflare'in herkese açık indirme sunucusundan süre ve "
            "boyut sınırıyla veri indirir. İndirme sırasında başka bir "
            "trafik varsa test atlanır; sonuç yük altındaki gecikmeyi de kaydeder.")
        aciklama.setObjectName("alt")
        aciklama.setWordWrap(True)
        kok.addWidget(aciklama)

        aralik_satir = QHBoxLayout()
        aralik_satir.addWidget(QLabel("Ölçüm aralığı"))
        aralik_satir.addStretch()
        self.aralik = Segment(["10 dk", "15 dk", "30 dk"])
        self.aralik.secildi.connect(self._kaydet)
        aralik_satir.addWidget(self.aralik)
        kok.addLayout(aralik_satir)

        boyut_satir = QHBoxLayout()
        boyut_satir.addWidget(QLabel("Test başına veri"))
        boyut_satir.addStretch()
        self.boyut = Segment(["2 MB", "5 MB", "10 MB"])
        self.boyut.secildi.connect(self._kaydet)
        boyut_satir.addWidget(self.boyut)
        kok.addLayout(boyut_satir)

        self.maliyet = QLabel("")
        self.maliyet.setObjectName("alt")
        self.maliyet.setWordWrap(True)
        kok.addWidget(self.maliyet)

        kok.addWidget(self._cizgi())
        kok.addWidget(self._bolum("VERİ TASARRUFU"))
        self.tasarruf = QCheckBox("Veri tasarrufu modunu aç")
        self.tasarruf.toggled.connect(self._kaydet)
        kok.addWidget(self.tasarruf)
        self.oto = QCheckBox("Ölçülü bağlantıda (metered) otomatik aç")
        self.oto.toggled.connect(self._kaydet)
        kok.addWidget(self.oto)

        self.durum = QLabel("")
        self.durum.setObjectName("alt")
        self.durum.setWordWrap(True)
        kok.addWidget(self.durum)

        self.sonuc = QLabel("")
        self.sonuc.setObjectName("alt")
        self.sonuc.setWordWrap(True)
        kok.addWidget(self.sonuc)

        kok.addWidget(self._cizgi())
        alt = QHBoxLayout()
        self.test = QPushButton("Şimdi test et")
        self.test.clicked.connect(self.test_istendi)
        alt.addWidget(self.test)
        alt.addStretch()
        kapat = QPushButton("Kapat")
        kapat.clicked.connect(self.close)
        alt.addWidget(kapat)
        kok.addLayout(alt)

    def yenile(self):
        """Ayarları ve son sonucu diskten okur."""
        a = hiz.ayarlar()
        self._hazir = False
        self.hiz_on.setChecked(bool(a["hiz_testi"]))
        self.tasarruf.setChecked(bool(a["veri_tasarrufu"]))
        self.oto.setChecked(bool(a["veri_tasarrufu_otomatik"]))
        aralik = int(a.get("hiz_aralik_dk", 15))
        self.aralik.sec(
            SATIR_ARALIK.index(aralik) if aralik in SATIR_ARALIK else 1, yay=False)
        boyut = int(a.get("hiz_boyut_mb", 5))
        self.boyut.sec(
            SATIR_BOYUT.index(boyut) if boyut in SATIR_BOYUT else 1, yay=False)
        self._hazir = True
        self._durum_yenile(a)

    def _kaydet(self, *_):
        if not self._hazir:
            return
        hiz.kaydet(
            hiz_testi=self.hiz_on.isChecked(),
            hiz_aralik_dk=SATIR_ARALIK[self.aralik.secili],
            hiz_boyut_mb=SATIR_BOYUT[self.boyut.secili],
            veri_tasarrufu=self.tasarruf.isChecked(),
            veri_tasarrufu_otomatik=self.oto.isChecked(),
        )
        self._durum_yenile()
        self.degisti.emit()

    def _durum_yenile(self, a=None):
        a = a or hiz.ayarlar()
        tasarruf = hiz.etkin_tasarruf(a)
        olculu = hiz.olculu_baglanti()
        test_aktif = bool(a["hiz_testi"]) and not tasarruf
        self.aralik.setEnabled(test_aktif)
        self.boyut.setEnabled(test_aktif)
        self.hiz_on.setEnabled(not tasarruf)
        if tasarruf:
            neden = "elle açıldı" if a.get("veri_tasarrufu") else "ölçülü bağlantı algılandı"
            self.durum.setText(
                f"Veri tasarrufu etkin ({neden}). Hız testi çalışmaz; "
                "ana ekranda yalnızca pasif kullanım hızı gösterilir.")
        elif olculu and not a.get("veri_tasarrufu_otomatik", True):
            self.durum.setText(
                "Bağlantı ölçülü görünüyor ancak otomatik tasarruf kapalı.")
        else:
            self.durum.setText(
                "Veri tasarrufu kapalı. Hız testi ayarlanan aralıkta çalışır.")
        aralik = int(a.get("hiz_aralik_dk", 15))
        boyut = int(a.get("hiz_boyut_mb", 5))
        gunluk = boyut * (24 * 60 / max(1, aralik))
        self.maliyet.setText(
            f"Test başına en fazla {boyut} MB · 24 saat açıkken günde yaklaşık "
            f"{gunluk:.0f} MB (süre sınırı erken dolarsa daha az).")

        son = self.depo.son_hiz()
        if not son:
            self.sonuc.setText("Henüz hız testi yapılmadı.")
        elif son.get("hata") and son.get("mbps") is None:
            self.sonuc.setText(
                f"Son test başarısız ({tema.zaman_metni(son['ts'])}): {son['hata']}")
        else:
            ek = ""
            if son.get("ping_ms") is not None:
                ek = f" · yük altında gecikme {son['ping_ms']:.0f} ms"
            self.sonuc.setText(
                f"Son test: {son['mbps']:.1f} Mbps · {son['mb']:.1f} MB · "
                f"{tema.zaman_metni(son['ts'])}{ek}")

    def test_durumu(self, calisiyor):
        a = hiz.ayarlar()
        self.test.setEnabled(not calisiyor and not hiz.etkin_tasarruf(a)
                             and bool(a["hiz_testi"]))
        self.test.setText("Test ediliyor…" if calisiyor else "Şimdi test et")
