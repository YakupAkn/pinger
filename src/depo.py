"""Yerel SQLite kaydı ve kesinti tespiti. Hiçbir veri dışarı gönderilmez."""
import sqlite3
import time

import ag
from wifi import KABLOLU

ESIK = 3          # üst üste bu kadar başarısız ölçüm = kesinti
ESIK_WIFI = 2     # Wi-Fi bağlı değilken bu kadar ölçüm = "Wi-Fi koptu" kesintisi
ARALIK = 3        # ilk ölçümün temsil ettiği süre (sn)
BOSLUK = 30       # ölçümler arası bu kadar sn fazlaysa (uyku/duraklatma) sıfırla
SAKLAMA_GUN = 30
PUAN_PENCERE_SN = 24 * 3600   # puan son 24 saati değerlendirir; eski kesintiler puanı kalıcı düşürmez
_PENCERE_ONBELLEK_SN = 60     # pencere sayaçları en fazla dakikada bir yeniden hesaplanır
JITTER_UST_MS = 500
DILIMLER = {"aksam": range(17, 23), "gece": range(0, 12)}   # yerel saat


class Depo:
    def __init__(self, yol):
        self.db = sqlite3.connect(yol)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS olcum (
                ts INTEGER NOT NULL, ms REAL, gw REAL, ssid TEXT);
            CREATE INDEX IF NOT EXISTS ix_olcum_ts ON olcum(ts);
            CREATE TABLE IF NOT EXISTS kesinti (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                baslangic INTEGER NOT NULL, bitis INTEGER, neden TEXT, ssid TEXT,
                not_metni TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS ag (
                ssid TEXT PRIMARY KEY, ilk INTEGER, son INTEGER,
                izlenen_sn REAL DEFAULT 0, n INTEGER DEFAULT 0, hata INTEGER DEFAULT 0,
                ms_topl REAL DEFAULT 0, ms_n INTEGER DEFAULT 0, ms_max REAL,
                jit_topl REAL DEFAULT 0, jit_n INTEGER DEFAULT 0,
                gw_topl REAL DEFAULT 0, gw_n INTEGER DEFAULT 0,
                kesinti_n INTEGER DEFAULT 0, wifi_kopma_n INTEGER DEFAULT 0,
                kopuk_sn REAL DEFAULT 0, en_uzun_sn REAL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS ag_ayar (
                ssid TEXT PRIMARY KEY, sifirla_ts INTEGER);
            CREATE TABLE IF NOT EXISTS deneyim (
                ssid TEXT, gun TEXT, puan REAL, PRIMARY KEY (ssid, gun));
            CREATE TABLE IF NOT EXISTS hiz_testi (
                ts INTEGER PRIMARY KEY, mbps REAL, mb REAL, sure REAL,
                boyut_mb REAL, ping_ms REAL, hata TEXT);
        """)
        # Eski sürümden gelen veritabanlarına ssid sütunu ekle
        for tablo in ("olcum", "kesinti"):
            sutunlar = [r[1] for r in self.db.execute(f"PRAGMA table_info({tablo})")]
            if "ssid" not in sutunlar:
                self.db.execute(f"ALTER TABLE {tablo} ADD COLUMN ssid TEXT")
        sutunlar = [r[1] for r in self.db.execute("PRAGMA table_info(kesinti)")]
        if "not_metni" not in sutunlar:
            self.db.execute("ALTER TABLE kesinti ADD COLUMN not_metni TEXT DEFAULT ''")
        self.db.commit()
        self._ag = {}
        self._ag_yukle()
        self._acik = None
        self._bekleyen = []
        self._son_ts = None
        self._sessiz = 0
        self._son_ag = None      # son bilinen Wi-Fi adı (kopmalar bu ağa yazılır)
        self.simdiki_ag = None   # arayüz için: şu an ölçümün yazıldığı ağ
        self._onceki_ms = None
        self._onceki_ag = None
        self._pencere = None
        self._pencere_son = 0
        self._trend = None
        self._trend_son = 0
        self._trend_gun = 0
        # Uygulama kesinti sürerken kapandıysa kaydı son ölçümde kapat
        son = self.db.execute("SELECT MAX(ts) FROM olcum").fetchone()[0]
        for kid, bas, neden, ssid in self.db.execute(
                "SELECT id, baslangic, neden, ssid FROM kesinti "
                "WHERE bitis IS NULL").fetchall():
            bit = max(bas, son or bas)
            self.db.execute("UPDATE kesinti SET bitis=? WHERE id=?", (bit, kid))
            self._bitir(bit - bas, neden, ssid)
        self.db.commit()

    # ------------------------------------------------------------ ağ sayaçları
    _SAYAC_ALANLARI = ("ssid", "ilk", "son", "izlenen_sn", "n", "hata", "ms_topl",
                       "ms_n", "ms_max", "jit_topl", "jit_n", "gw_topl", "gw_n",
                       "kesinti_n", "wifi_kopma_n", "kopuk_sn", "en_uzun_sn")

    def _ag_yukle(self):
        for satir in self.db.execute(
                "SELECT %s FROM ag" % ",".join(self._SAYAC_ALANLARI)):
            self._ag[satir[0]] = dict(zip(self._SAYAC_ALANLARI, satir))

    def _sayac(self, ssid, ts):
        c = self._ag.get(ssid)
        if c is None:
            c = dict.fromkeys(self._SAYAC_ALANLARI, 0)
            c.update(ssid=ssid, ilk=ts, son=ts, ms_max=None)
            self._ag[ssid] = c
        return c

    def _sayac_yaz(self, c):
        self.db.execute(
            "INSERT OR REPLACE INTO ag (%s) VALUES (%s)" % (
                ",".join(self._SAYAC_ALANLARI),
                ",".join("?" * len(self._SAYAC_ALANLARI))),
            [c[k] for k in self._SAYAC_ALANLARI])

    def _bitir(self, sure, neden, ssid):
        """Kapanan bir kesintiyi ağın birikimli sayaçlarına işler."""
        if ssid is None:
            return
        c = self._sayac(ssid, int(time.time()))
        sure = max(0, sure)
        c["kesinti_n"] += 1
        c["kopuk_sn"] += sure
        c["en_uzun_sn"] = max(c["en_uzun_sn"], sure)
        if neden == "wifi":
            c["wifi_kopma_n"] += 1
        self._sayac_yaz(c)

    def _ag_belirle(self, ssid, wifi_var, ms):
        """Ölçümün hangi ağa yazılacağı. Wi-Fi koptuysa son bilinen Wi-Fi'ye."""
        if ssid:
            self._son_ag = ssid
            return ssid
        if ms is not None or not wifi_var:
            return KABLOLU            # Wi-Fi yok ama internet var / hiç Wi-Fi adaptörü yok
        return self._son_ag           # Wi-Fi koptu: kopma o ağın hanesine yazılır

    # ------------------------------------------------------------ yazma
    def ekle(self, o):
        """Ölçümü kaydeder, kesinti olaylarını döndürür."""
        ts, ms = o["zaman"], o["ms"]
        olaylar = []
        if self._son_ts is not None and ts - self._son_ts > BOSLUK:
            self.kes()
        dt = ARALIK if self._son_ts is None else ts - self._son_ts
        self._son_ts = ts

        ssid, wifi_var = o.get("ssid"), o.get("wifi_var", False)
        o["wifi_kopuk"] = bool(wifi_var and not ssid and ms is None)
        ag = self._ag_belirle(ssid, wifi_var, ms)
        o["ag"] = ag
        self.simdiki_ag = ag
        self.db.execute("INSERT INTO olcum VALUES (?,?,?,?)", (ts, ms, o["gw"], ag))
        self._ag_olcum(ag, ts, dt, ms, o["gw"])

        if self._sessiz > 0:
            self._sessiz -= 1
            if ms is None:
                self.db.commit()
                return olaylar

        if ms is None:
            self._bekleyen.append(o)
            n = len(self._bekleyen)
            wifi_hepsi = all(b["wifi_kopuk"] for b in self._bekleyen)
            if self._acik is None and (n >= ESIK or (n >= ESIK_WIFI and wifi_hepsi)):
                self._acik = {"id": None, "baslangic": self._bekleyen[0]["zaman"],
                              "ssid": self._bekleyen[0]["ag"],
                              "toplam": 0, "yerel": 0, "bilinen": 0, "wifi": 0}
                for b in self._bekleyen:
                    self._say(b)
                cur = self.db.execute(
                    "INSERT INTO kesinti (baslangic, bitis, neden, ssid) "
                    "VALUES (?,NULL,?,?)",
                    (self._acik["baslangic"], self._neden(), self._acik["ssid"]))
                self._acik["id"] = cur.lastrowid
                olaylar.append(("basladi", {"baslangic": self._acik["baslangic"],
                                            "neden": self._neden()}))
            elif self._acik is not None:
                self._say(o)
                if self._acik["ssid"] is None and ag is not None:
                    self._acik["ssid"] = ag
                    self.db.execute("UPDATE kesinti SET ssid=? WHERE id=?",
                                    (ag, self._acik["id"]))
                self.db.execute("UPDATE kesinti SET neden=? WHERE id=?",
                                (self._neden(), self._acik["id"]))
        else:
            if self._acik is not None:
                sure = ts - self._acik["baslangic"]
                neden = self._neden()
                self.db.execute("UPDATE kesinti SET bitis=?, neden=? WHERE id=?",
                                (ts, neden, self._acik["id"]))
                self._bitir(sure, neden, self._acik["ssid"])
                olaylar.append(("bitti", {"sure": sure, "neden": neden,
                                          "ssid": self._acik["ssid"]}))
                self._acik = None
            self._bekleyen.clear()
        self.db.commit()
        return olaylar

    def _ag_olcum(self, ag, ts, dt, ms, gw):
        """Ölçümü ağın birikimli sayaçlarına ekler (ortalama, jitter, kayıp...)."""
        if ag is None:
            return
        c = self._sayac(ag, ts)
        c["son"] = ts
        c["izlenen_sn"] += min(dt, BOSLUK)
        c["n"] += 1
        if ms is None:
            c["hata"] += 1
        else:
            c["ms_topl"] += ms
            c["ms_n"] += 1
            c["ms_max"] = ms if c["ms_max"] is None else max(c["ms_max"], ms)
            if self._onceki_ms is not None and self._onceki_ag == ag:
                c["jit_topl"] += abs(ms - self._onceki_ms)
                c["jit_n"] += 1
            self._onceki_ms, self._onceki_ag = ms, ag
        if gw is not None:
            c["gw_topl"] += gw
            c["gw_n"] += 1
        self._sayac_yaz(c)

    def _say(self, o):
        a = self._acik
        a["toplam"] += 1
        if o.get("wifi_kopuk"):
            a["wifi"] += 1
        if o["gw_var"]:
            a["bilinen"] += 1
            if o["gw"] is None:
                a["yerel"] += 1

    def _neden(self):
        a = self._acik
        if a is None:
            return "bilinmiyor"
        if a["wifi"] > 0 and a["wifi"] * 2 >= a["toplam"]:
            return "wifi"          # cihaz Wi-Fi ağına bağlı değildi
        if a["bilinen"] == 0:
            return "bilinmiyor"
        return "yerel" if a["yerel"] * 2 >= a["bilinen"] else "internet"

    def kes(self):
        """Duraklatma / uyku / çıkış: açık kesintiyi son ölçümde kapatır."""
        if self._acik is not None:
            bitis = max(self._son_ts or 0, self._acik["baslangic"])
            neden = self._neden()
            self.db.execute("UPDATE kesinti SET bitis=?, neden=? WHERE id=?",
                            (bitis, neden, self._acik["id"]))
            self._bitir(bitis - self._acik["baslangic"], neden, self._acik["ssid"])
            self._acik = None
        self._bekleyen.clear()
        self._son_ts = None
        self._onceki_ms = None
        self._sessiz = 3
        self.db.commit()

    def temizle(self):
        sinir = int(time.time()) - SAKLAMA_GUN * 86400
        self.db.execute("DELETE FROM olcum WHERE ts < ?", (sinir,))
        self.db.execute("DELETE FROM kesinti WHERE bitis IS NOT NULL AND bitis < ?",
                        (sinir,))
        self.db.commit()

    def kapat(self):
        try:
            self.db.commit()
            self.db.close()
        except sqlite3.Error:
            pass

    # ------------------------------------------------------------ okuma
    def acik_baslangic(self):
        return self._acik["baslangic"] if self._acik else None

    def acik_neden(self):
        return self._neden() if self._acik else None

    def son_zaman(self):
        return self.db.execute("SELECT MAX(ts) FROM olcum").fetchone()[0]

    def kovalar(self, sn, kova, son):
        return self.db.execute(
            "SELECT (ts/?)*? AS b, AVG(ms), MAX(ms), "
            "COALESCE(SUM(ms IS NULL),0), COUNT(*) FROM olcum "
            "WHERE ts > ? AND ts <= ? GROUP BY b ORDER BY b",
            (kova, kova, son - sn, son)).fetchall()

    def istatistik(self, sn, son):
        t0 = son - sn
        ort, n, hata = self.db.execute(
            "SELECT AVG(ms), COUNT(*), COALESCE(SUM(ms IS NULL),0) "
            "FROM olcum WHERE ts > ? AND ts <= ?", (t0, son)).fetchone()
        jitter = None
        try:
            jitter = self.db.execute(
                "SELECT AVG(ABS(ms - onceki)) FROM (SELECT ms, "
                "LAG(ms) OVER (ORDER BY ts) AS onceki FROM olcum "
                "WHERE ts > ? AND ts <= ? AND ms IS NOT NULL) "
                "WHERE onceki IS NOT NULL", (t0, son)).fetchone()[0]
        except sqlite3.OperationalError:
            pass
        satirlar = self.db.execute(
            "SELECT baslangic, COALESCE(bitis, ?) FROM kesinti "
            "WHERE baslangic <= ? AND COALESCE(bitis, ?) >= ?",
            (son, son, son, t0)).fetchall()
        kesinti = sum(max(0, min(b, son) - max(a, t0)) for a, b in satirlar)
        return {"ort": ort, "jitter": jitter, "n": n,
                "kayip": (hata / n * 100.0) if n else None,
                "kesinti_sn": kesinti}

    def kesintiler(self, limit=100):
        satirlar = self.db.execute(
            "SELECT id, baslangic, bitis, neden, ssid, not_metni FROM kesinti "
            "ORDER BY baslangic DESC LIMIT ?", (limit,)).fetchall()
        return [{"id": i, "bas": b, "bit": e, "neden": n or "bilinmiyor", "ag": a,
                 "not": t or ""} for i, b, e, n, a, t in satirlar]

    def kesintiler_ag(self, ssid, limit=200):
        satirlar = self.db.execute(
            "SELECT id, baslangic, bitis, neden, not_metni FROM kesinti WHERE ssid = ? "
            "ORDER BY baslangic DESC LIMIT ?", (ssid, limit)).fetchall()
        return [{"id": i, "bas": b, "bit": e, "neden": n or "bilinmiyor", "not": t or ""}
                for i, b, e, n, t in satirlar]

    def not_ekle(self, kid, metin):
        """Bir kesintiye kullanıcı notu ekler (boş metin notu siler)."""
        self.db.execute("UPDATE kesinti SET not_metni=? WHERE id=?",
                        ((metin or "").strip(), kid))
        self.db.commit()

    def kesinti_baglam(self, bas, bit):
        """Bir kesintinin çevresindeki ölçümler: önce/sonra yanıt ve yanıtsız sayısı."""
        bit = int(time.time()) if bit is None else bit
        onceki = self.db.execute(
            "SELECT ts, ms FROM olcum WHERE ts < ? AND ms IS NOT NULL "
            "ORDER BY ts DESC LIMIT 1", (bas,)).fetchone()
        sonraki = self.db.execute(
            "SELECT ts, ms FROM olcum WHERE ts > ? AND ms IS NOT NULL "
            "ORDER BY ts LIMIT 1", (bit,)).fetchone()
        n, yanitsiz, gw_yanit = self.db.execute(
            "SELECT COUNT(*), COALESCE(SUM(ms IS NULL),0), COUNT(gw) FROM olcum "
            "WHERE ts >= ? AND ts < ?", (bas, bit)).fetchone()
        return {"onceki": onceki, "sonraki": sonraki,
                "olcum": n or 0, "yanitsiz": yanitsiz or 0,
                "gw_yanit": gw_yanit or 0, "gw_yok": (n or 0) - (gw_yanit or 0)}

    # ------------------------------------------------------------ puan sıfırlama
    def puan_sifirla(self, ssid):
        """Ağın puan penceresini şu andan başlatır. Hiçbir ölçüm silinmez."""
        self.db.execute("INSERT OR REPLACE INTO ag_ayar (ssid, sifirla_ts) VALUES (?,?)",
                        (ssid, int(time.time())))
        self.db.commit()
        self._pencere = None
        self._trend = None

    def puan_sifirlama_ts(self, ssid):
        """Son sıfırlama zamanı; hiç sıfırlanmadıysa None."""
        satir = self.db.execute("SELECT sifirla_ts FROM ag_ayar WHERE ssid = ?",
                                (ssid,)).fetchone()
        return satir[0] if satir else None

    # ------------------------------------------------------------ deneyim puanı
    def deneyim_kaydet(self, ssid, puan, ts=None):
        """O günün 0-10 deneyim puanını yazar; None puanı siler."""
        gun = _gun(ts or time.time())
        if puan is None:
            self.db.execute("DELETE FROM deneyim WHERE ssid=? AND gun=?", (ssid, gun))
        else:
            self.db.execute("INSERT OR REPLACE INTO deneyim VALUES (?,?,?)",
                            (ssid, gun, float(puan)))
        self.db.commit()
        self._pencere = None
        self._trend = None

    def deneyim_oku(self, ssid, ts=None):
        r = self.db.execute("SELECT puan FROM deneyim WHERE ssid=? AND gun=?",
                            (ssid, _gun(ts or time.time()))).fetchone()
        return r[0] if r else None

    def _deneyim_guncel(self, ssid, simdi):
        """Bugünün puanı tam, dününki yarım ağırlıkla; ikisi de yoksa None."""
        var = [(p, w) for p, w in ((self.deneyim_oku(ssid, simdi), 1.0),
               (self.deneyim_oku(ssid, simdi - 86400), 0.5)) if p is not None]
        return sum(p * w for p, w in var) / sum(w for _, w in var) if var else None

    # ------------------------------------------------------------ hız testi
    def hiz_ekle(self, o):
        """Tamamlanan bir hız testini kaydeder (hata varsa yine de saklanır)."""
        self.db.execute(
            "INSERT OR REPLACE INTO hiz_testi "
            "(ts, mbps, mb, sure, boyut_mb, ping_ms, hata) VALUES (?,?,?,?,?,?,?)",
            (int(o.get("ts") or time.time()), o.get("mbps"), o.get("mb"),
             o.get("sure"), o.get("boyut_mb"), o.get("ping_ms"), o.get("hata")))
        self.db.commit()

    def son_hiz(self):
        """Son hız testi kaydı; hiç yoksa None."""
        satir = self.db.execute(
            "SELECT ts, mbps, mb, sure, boyut_mb, ping_ms, hata FROM hiz_testi "
            "ORDER BY ts DESC LIMIT 1").fetchone()
        return _hiz_kaydi(satir) if satir else None

    def hiz_gecmis(self, limit=24):
        return [_hiz_kaydi(s) for s in self.db.execute(
            "SELECT ts, mbps, mb, sure, boyut_mb, ping_ms, hata FROM hiz_testi "
            "ORDER BY ts DESC LIMIT ?", (limit,))]

    # ------------------------------------------------------------ ağlar
    def _pencere_sayaclari(self):
        """Ağ başına puanlama sayaçları.

        Son 24 saat alınır; 2 saatten az ölçüm varsa pencere geçmişe doğru
        genişletilir. Sıfırlama öncesine hiç bakılmaz.
        """
        simdi = int(time.time())
        if (self._pencere is not None and simdi >= self._pencere_son
                and simdi - self._pencere_son < _PENCERE_ONBELLEK_SN):
            return self._pencere
        en_az = ag.GUVENILIR_SN // ARALIK
        kesintiler = self._kapali_kesintiler()
        p = {}
        for ssid in list(self._ag):
            sifir = self.puan_sifirlama_ts(ssid) or 0
            sql = "SELECT ts, ms, gw FROM olcum WHERE ssid=? AND ts>? "
            satirlar = self.db.execute(sql + "ORDER BY ts",
                                       (ssid, max(sifir, simdi - PUAN_PENCERE_SN))).fetchall()
            t0 = max(sifir, simdi - PUAN_PENCERE_SN)
            if len(satirlar) < en_az:
                satirlar = self.db.execute(sql + "ORDER BY ts DESC LIMIT ?",
                                           (ssid, sifir, en_az)).fetchall()[::-1]
                if satirlar:
                    t0 = min(t0, satirlar[0][0] - ARALIK)
            if not satirlar:
                continue
            c = _sayac_kur(ssid, satirlar, kesintiler.get(ssid, []), t0, simdi)
            c["dilim"] = {}
            for ad, saatler in DILIMLER.items():
                secili = [r for r in satirlar if time.localtime(r[0]).tm_hour in saatler]
                if secili:
                    c["dilim"][ad] = _sayac_kur(ssid, secili, kesintiler.get(ssid, []),
                                                t0, simdi, saatler)
            p[ssid] = c
        self._pencere, self._pencere_son = p, simdi
        return p

    def _kapali_kesintiler(self):
        sonuc = {}
        for ssid, bas, bit, neden in self.db.execute(
                "SELECT ssid, baslangic, bitis, neden FROM kesinti "
                "WHERE ssid IS NOT NULL AND bitis IS NOT NULL"):
            sonuc.setdefault(ssid, []).append((bas, bit, neden))
        return sonuc

    def ag_sayaclari(self):
        """{ssid: sayaç sözlüğü}. 'pencere' alanı puan penceresinin sayaçlarıdır."""
        pencere = self._pencere_sayaclari()
        sonuc = {}
        for k, v in self._ag.items():
            c = dict(v)
            c["pencere"] = pencere.get(k)
            c["deneyim"] = self._deneyim_guncel(k, int(time.time()))
            if c["pencere"] is None and self.puan_sifirlama_ts(k) is not None:
                # birikimli sayaçlar sıfırlama öncesini de içerir, onlara dönülmez
                bos = dict.fromkeys(self._SAYAC_ALANLARI, 0)
                bos.update(ssid=k, ms_max=None)
                c["pencere"] = bos
            sonuc[k] = c
        return sonuc

    def ag_trendleri(self, gun=7):
        """{ssid: [(gün başlangıcı, puan veya None), ...]} — son N günün günlük puanı.

        Ağ listesindeki sparkline ve detay sayfasındaki trend grafiği için kullanılır.
        5 dakikada bir yeniden hesaplanır.
        """
        simdi = int(time.time())
        if (self._trend is not None and gun == self._trend_gun
                and simdi - self._trend_son < 300):
            return self._trend
        t = time.localtime(simdi)
        gunler = [int(time.mktime((t.tm_year, t.tm_mon, t.tm_mday - i, 0, 0, 0, 0, 0, -1)))
                  for i in range(gun - 1, -1, -1)]
        kesintiler = self._kapali_kesintiler()
        deger = {}
        for g, son in zip(gunler, gunler[1:] + [simdi + 1]):
            gruplar = {}
            for ssid, ts, ms, gw in self.db.execute(
                    "SELECT ssid, ts, ms, gw FROM olcum WHERE ts >= ? AND ts < ? "
                    "AND ssid IS NOT NULL ORDER BY ts", (g, son)):
                gruplar.setdefault(ssid, []).append((ts, ms, gw))
            for ssid, satirlar in gruplar.items():
                c = _sayac_kur(ssid, satirlar, kesintiler.get(ssid, []), g, son)
                veri = {**c, "ilk": g, "son": son, "deneyim": self.deneyim_oku(ssid, g)}
                deger.setdefault(ssid, {})[g] = ag.ozet(veri)["puan"]
        sonuc = {ssid: [(g, d.get(g)) for g in gunler]
                 for ssid, d in deger.items()}
        self._trend, self._trend_son, self._trend_gun = sonuc, simdi, gun
        return sonuc

    def acik_kesinti_bilgisi(self):
        """Süren kesinti varsa (ağ, şimdiye kadarki süre sn), yoksa None."""
        if self._acik is None:
            return None
        ssid = self._acik["ssid"]
        # kesinti sıfırlamadan önce başladıysa yalnızca sonrası puana sayılır
        bas = max(self._acik["baslangic"], self.puan_sifirlama_ts(ssid) or 0)
        return (ssid, max(0, (self._son_ts or bas) - bas))

    def ozet(self):
        ilk, son, n, ort, hata = self.db.execute(
            "SELECT MIN(ts), MAX(ts), COUNT(*), AVG(ms), "
            "COALESCE(SUM(ms IS NULL),0) FROM olcum").fetchone()
        return {"ilk": ilk, "son": son, "n": n, "ort": ort,
                "kayip": (hata / n * 100.0) if n else None}


def _gun(ts):
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def _hiz_kaydi(s):
    return {"ts": s[0], "mbps": s[1], "mb": s[2], "sure": s[3],
            "boyut_mb": s[4], "ping_ms": s[5], "hata": s[6]}


def _yuzdelik(sirali, q):
    return sirali[min(len(sirali) - 1, int(q * len(sirali)))] if sirali else None


def _ortusen(bas, bit, saatler):
    """[bas, bit) aralığının verilen yerel saatlere denk gelen süresi."""
    if saatler is None:
        return bit - bas
    toplam, t = 0, bas
    while t < bit:
        z = time.localtime(t)
        sonraki = min(bit, t + 3600 - z.tm_min * 60 - z.tm_sec)
        if z.tm_hour in saatler:
            toplam += sonraki - t
        t = sonraki
    return toplam


def _sayac_kur(ssid, satirlar, kesintiler, t0, t1, saatler=None):
    """(ts, ms, gw) satırları ve kesintilerden puanlama sayacı."""
    c = dict.fromkeys(Depo._SAYAC_ALANLARI, 0)
    mss = [m for _, m, _ in satirlar if m is not None]
    gws = [g for _, _, g in satirlar if g is not None]
    farklar, onceki = [], None
    for ts, ms, _ in satirlar:
        if ms is None:
            continue
        if onceki is not None and ts - onceki[0] <= BOSLUK:
            farklar.append(min(abs(ms - onceki[1]), JITTER_UST_MS))
        onceki = (ts, ms)
    sirali = sorted(mss)
    c.update(ssid=ssid, n=len(satirlar), izlenen_sn=len(satirlar) * ARALIK,
             hata=len(satirlar) - len(mss), ms_n=len(mss), ms_topl=sum(mss),
             ms_max=sirali[-1] if sirali else None, gw_n=len(gws), gw_topl=sum(gws),
             jit_n=len(farklar), jit_topl=sum(farklar),
             p50=_yuzdelik(sirali, 0.5), p95=_yuzdelik(sirali, 0.95),
             yerel_hata=sum(1 for _, m, g in satirlar if m is None and g is None),
             kopuk_agirlikli=0.0, kopuk_yerel=0.0, kopuk_isp=0.0,
             pencere_baslangic=t0)
    for bas, bit, neden in kesintiler:
        a, b = max(bas, t0), min(bit, t1)
        sure = _ortusen(a, b, saatler) if b > a else 0
        if sure <= 0:
            continue
        agr = sure * ag.kesinti_katsayisi(bit - bas)
        c["kesinti_n"] += 1
        c["wifi_kopma_n"] += neden == "wifi"
        c["kopuk_sn"] += sure
        c["kopuk_agirlikli"] += agr
        c["en_uzun_sn"] = max(c["en_uzun_sn"], sure)
        if neden in ("wifi", "yerel"):
            c["kopuk_yerel"] += agr
        elif neden == "internet":
            c["kopuk_isp"] += agr
    return c
