"""Yerel SQLite kaydı ve kesinti tespiti. Hiçbir veri dışarı gönderilmez."""
import sqlite3
import time

ESIK = 3          # üst üste bu kadar başarısız ölçüm = kesinti
BOSLUK = 30       # ölçümler arası bu kadar sn fazlaysa (uyku/duraklatma) sıfırla
SAKLAMA_GUN = 30


class Depo:
    def __init__(self, yol):
        self.db = sqlite3.connect(yol)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS olcum (
                ts INTEGER NOT NULL, ms REAL, gw REAL);
            CREATE INDEX IF NOT EXISTS ix_olcum_ts ON olcum(ts);
            CREATE TABLE IF NOT EXISTS kesinti (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                baslangic INTEGER NOT NULL, bitis INTEGER, neden TEXT);
        """)
        # Uygulama kesinti sürerken kapandıysa kaydı son ölçümde kapat
        self.db.execute(
            "UPDATE kesinti SET bitis = max(baslangic, COALESCE("
            "(SELECT MAX(ts) FROM olcum), baslangic)) WHERE bitis IS NULL")
        self.db.commit()
        self._acik = None
        self._bekleyen = []
        self._son_ts = None
        self._sessiz = 0

    # ------------------------------------------------------------ yazma
    def ekle(self, o):
        """Ölçümü kaydeder, kesinti olaylarını döndürür."""
        ts, ms = o["zaman"], o["ms"]
        olaylar = []
        if self._son_ts is not None and ts - self._son_ts > BOSLUK:
            self.kes()
        self._son_ts = ts
        self.db.execute("INSERT INTO olcum VALUES (?,?,?)", (ts, ms, o["gw"]))

        if self._sessiz > 0:
            self._sessiz -= 1
            if ms is None:
                self.db.commit()
                return olaylar

        if ms is None:
            self._bekleyen.append(o)
            if self._acik is None and len(self._bekleyen) >= ESIK:
                self._acik = {"id": None, "baslangic": self._bekleyen[0]["zaman"],
                              "toplam": 0, "yerel": 0, "bilinen": 0}
                for b in self._bekleyen:
                    self._say(b)
                cur = self.db.execute(
                    "INSERT INTO kesinti (baslangic, bitis, neden) VALUES (?,NULL,?)",
                    (self._acik["baslangic"], self._neden()))
                self._acik["id"] = cur.lastrowid
                olaylar.append(("basladi", {"baslangic": self._acik["baslangic"]}))
            elif self._acik is not None:
                self._say(o)
                self.db.execute("UPDATE kesinti SET neden=? WHERE id=?",
                                (self._neden(), self._acik["id"]))
        else:
            if self._acik is not None:
                sure = ts - self._acik["baslangic"]
                neden = self._neden()
                self.db.execute("UPDATE kesinti SET bitis=?, neden=? WHERE id=?",
                                (ts, neden, self._acik["id"]))
                olaylar.append(("bitti", {"sure": sure, "neden": neden}))
                self._acik = None
            self._bekleyen.clear()
        self.db.commit()
        return olaylar

    def _say(self, o):
        a = self._acik
        a["toplam"] += 1
        if o["gw_var"]:
            a["bilinen"] += 1
            if o["gw"] is None:
                a["yerel"] += 1

    def _neden(self):
        a = self._acik
        if a is None or a["bilinen"] == 0:
            return "bilinmiyor"
        return "yerel" if a["yerel"] * 2 >= a["bilinen"] else "internet"

    def kes(self):
        """Duraklatma / uyku / çıkış: açık kesintiyi son ölçümde kapatır."""
        if self._acik is not None:
            bitis = max(self._son_ts or 0, self._acik["baslangic"])
            self.db.execute("UPDATE kesinti SET bitis=?, neden=? WHERE id=?",
                            (bitis, self._neden(), self._acik["id"]))
            self._acik = None
        self._bekleyen.clear()
        self._son_ts = None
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
            "SELECT baslangic, bitis, neden FROM kesinti "
            "ORDER BY baslangic DESC LIMIT ?", (limit,)).fetchall()
        return [{"bas": b, "bit": e, "neden": n or "bilinmiyor"}
                for b, e, n in satirlar]

    def ozet(self):
        ilk, son, n, ort, hata = self.db.execute(
            "SELECT MIN(ts), MAX(ts), COUNT(*), AVG(ms), "
            "COALESCE(SUM(ms IS NULL),0) FROM olcum").fetchone()
        return {"ilk": ilk, "son": son, "n": n, "ort": ort,
                "kayip": (hata / n * 100.0) if n else None}
