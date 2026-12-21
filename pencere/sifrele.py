"""Konuşma metinleri için doğrulanmış simetrik şifreleme (C44). Yalnızca Python standart kütüphanesi.

Biçim: `enc:v1:<base64(salt[16] + nonce[16] + hmac[32] + ciphertext)>`
Anahtar türetme: PBKDF2-HMAC-SHA256 (200.000 yineleme).
Şifreleme + bütünlük: SHA-256 CTR akış şifresi + Encrypt-then-MAC (HMAC-SHA256).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sqlite3
import struct

ON_EK = "enc:v1:"
YINELEME = 200_000


def sifreli_mi(metin: str | None) -> bool:
    return isinstance(metin, str) and metin.startswith(ON_EK)


def _anahtarlar(parola: str, tuz: bytes) -> tuple[bytes, bytes]:
    if not parola:
        raise ValueError("Şifreleme parolası boş olamaz.")
    ham = hashlib.pbkdf2_hmac("sha256", parola.encode("utf-8"), tuz, YINELEME, dklen=64)
    return ham[:32], ham[32:]


def _akis(anahtar: bytes, nonce: bytes, uzunluk: int) -> bytes:
    cikti = bytearray()
    sayac = 0
    while len(cikti) < uzunluk:
        blok = hmac.new(anahtar, nonce + struct.pack(">Q", sayac), hashlib.sha256).digest()
        cikti.extend(blok)
        sayac += 1
    return bytes(cikti[:uzunluk])


def sifrele(metin: str, parola: str) -> str:
    """Metni parolayla doğrulanmış biçimde şifreler."""
    tuz = os.urandom(16)
    nonce = os.urandom(16)
    k_enc, k_mac = _anahtarlar(parola, tuz)
    veri = (metin or "").encode("utf-8")
    anahtar_akisi = _akis(k_enc, nonce, len(veri))
    sifreli = bytes(a ^ b for a, b in zip(veri, anahtar_akisi))
    etiket = hmac.new(k_mac, tuz + nonce + sifreli, hashlib.sha256).digest()
    return ON_EK + base64.urlsafe_b64encode(tuz + nonce + etiket + sifreli).decode("ascii")


def coz(metin: str, parola: str) -> str:
    """Doğrulanmış şifreli metni çözer; parola yanlışsa veya veri bozulduysa ValueError fırlatır."""
    if not sifreli_mi(metin):
        return metin
    try:
        ham = base64.urlsafe_b64decode(metin[len(ON_EK):].encode("ascii"))
    except Exception as hata:
        raise ValueError("Şifreli veri biçimi geçersiz.") from hata
    if len(ham) < 64:
        raise ValueError("Şifreli veri eksik.")
    tuz, nonce, etiket, sifreli = ham[:16], ham[16:32], ham[32:64], ham[64:]
    k_enc, k_mac = _anahtarlar(parola, tuz)
    beklenen = hmac.new(k_mac, tuz + nonce + sifreli, hashlib.sha256).digest()
    if not hmac.compare_digest(etiket, beklenen):
        raise ValueError("Parola yanlış veya şifreli konuşma bozulmuş.")
    anahtar_akisi = _akis(k_enc, nonce, len(sifreli))
    return bytes(a ^ b for a, b in zip(sifreli, anahtar_akisi)).decode("utf-8")


def sohbet_sifrele(db, parola: str) -> int:
    """Veritabanındaki şifrelenmemiş konuşma mesaj ve yanıtlarını şifreler."""
    sayac = 0
    with db:
        for r in db.execute("SELECT id, mesaj, yanit FROM tur").fetchall():
            m, y = r["mesaj"] or "", r["yanit"] or ""
            if sifreli_mi(m) and (not y or sifreli_mi(y)):
                continue
            yeni_m = m if sifreli_mi(m) else sifrele(m, parola)
            yeni_y = y if (not y or sifreli_mi(y)) else sifrele(y, parola)
            db.execute("UPDATE tur SET mesaj=?, yanit=? WHERE id=?", (yeni_m, yeni_y, r["id"]))
            sayac += 1
    return sayac


def sohbet_coz(db, parola: str) -> int:
    """Veritabanındaki şifreli konuşma mesaj ve yanıtlarını çözer."""
    sayac = 0
    cozulenler = []
    for r in db.execute("SELECT id, mesaj, yanit FROM tur").fetchall():
        m, y = r["mesaj"] or "", r["yanit"] or ""
        if sifreli_mi(m) or sifreli_mi(y):
            cozulenler.append((coz(m, parola), coz(y, parola), r["id"]))
    with db:
        for m, y, tid in cozulenler:
            db.execute("UPDATE tur SET mesaj=?, yanit=? WHERE id=?", (m, y, tid))
            sayac += 1
    return sayac


# --- kayıt dosyasının tamamı için ---------------------------------------------

ON_EK2 = "enc:v2:"
ALANLAR = {"tur": ("mesaj", "yanit", "ogeler"), "sohbet": ("baslik",), "taslak": ("metin",),
           "denetim_kaydi": ("baslik",), "test_kaydi": ("cikti",), "gorev": ("baslik", "aciklama")}
KILITLI = "(kilitli)"


class Kasa:
    """Sohbet kaydındaki metinleri parolayla saklar. Anahtar parola yazılınca bir kez türetilir ve yalnızca bellekte durur.

    Yazma, veritabanı tetikleyicileriyle şifrelenir; okuma, satırlar gelirken çözülür. Böylece sorgular değişmez.
    Parola kaybolursa metinler geri getirilemez."""

    def __init__(self, db):
        self.db, self.anahtar = db, None
        db.create_function("metin_sifrele", 1, self.sifrele)
        db.create_function("metin_coz", 1, self.coz)
        db.row_factory = lambda imlec, satir: sqlite3.Row(imlec, tuple(map(self.coz, satir)))
        self.bilgi = self._oku()

    def _oku(self):
        r = self.db.execute("SELECT deger FROM ayar WHERE ad='sifre'").fetchone()
        return json.loads(r[0]) if r else None

    @property
    def etkin(self):
        return self.bilgi is not None

    @property
    def kilitli(self):
        return self.etkin and self.anahtar is None

    @staticmethod
    def _turet(parola, bilgi):
        ham = hashlib.pbkdf2_hmac("sha256", parola.encode("utf-8"), bytes.fromhex(bilgi["tuz"]), bilgi["yineleme"], dklen=64)
        return ham[:32], ham[32:]

    def ac(self, parola):
        """Parola doğruysa anahtarı belleğe alır."""
        if not self.etkin:
            return False
        anahtar = self._turet(parola or "", self.bilgi)
        if not hmac.compare_digest(hmac.new(anahtar[1], b"araclar", hashlib.sha256).hexdigest(), self.bilgi["sinama"]):
            return False
        self.anahtar = anahtar
        var = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        with self.db:  # parola kurulduktan sonra eklenen tablolar
            for tablo in ALANLAR:
                if f"sifre_{tablo}_ekle" not in var:
                    self._koru(tablo)
        return True

    def _koru(self, tablo):
        alanlar = ALANLAR[tablo]
        degerler = ", ".join(f"{a}=metin_sifrele({a})" for a in alanlar)
        self.db.execute(f"UPDATE {tablo} SET {degerler}")
        self.db.execute(f"CREATE TRIGGER sifre_{tablo}_ekle AFTER INSERT ON {tablo} "
                        f"BEGIN UPDATE {tablo} SET {degerler} WHERE rowid=NEW.rowid; END")
        self.db.execute(f"CREATE TRIGGER sifre_{tablo}_yaz AFTER UPDATE OF {', '.join(alanlar)} ON {tablo} "
                        f"BEGIN UPDATE {tablo} SET {degerler} WHERE rowid=NEW.rowid; END")

    @staticmethod
    def _karistir(anahtar, nonce, veri):
        akis = hashlib.shake_256(anahtar + nonce).digest(len(veri))
        return (int.from_bytes(veri, "big") ^ int.from_bytes(akis, "big")).to_bytes(len(veri), "big")

    def sifrele(self, metin):
        if not isinstance(metin, str) or not metin or metin.startswith(ON_EK2):
            return metin
        if self.anahtar is None:
            raise ValueError("Sohbetler kilitli.")
        nonce = os.urandom(16)
        govde = self._karistir(self.anahtar[0], nonce, metin.encode("utf-8"))
        etiket = hmac.new(self.anahtar[1], nonce + govde, hashlib.sha256).digest()
        return ON_EK2 + base64.b64encode(nonce + etiket + govde).decode("ascii")

    def coz(self, metin):
        if not isinstance(metin, str) or not metin.startswith(ON_EK2):
            return metin
        if self.anahtar is None:
            return KILITLI
        try:
            ham = base64.b64decode(metin[len(ON_EK2):])
        except ValueError:
            return metin
        nonce, etiket, govde = ham[:16], ham[16:48], ham[48:]
        if not hmac.compare_digest(etiket, hmac.new(self.anahtar[1], nonce + govde, hashlib.sha256).digest()):
            return metin
        return self._karistir(self.anahtar[0], nonce, govde).decode("utf-8")

    def kur(self, parola):
        bilgi = {"tuz": os.urandom(16).hex(), "yineleme": 600_000}
        self.anahtar = self._turet(parola, bilgi)
        bilgi["sinama"] = hmac.new(self.anahtar[1], b"araclar", hashlib.sha256).hexdigest()
        try:
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO ayar VALUES ('sifre',?)", (json.dumps(bilgi),))
                for tablo in ALANLAR:
                    self._koru(tablo)
        except sqlite3.Error:
            self.anahtar = None
            raise
        self.bilgi = bilgi
        self.db.execute("VACUUM")  # silinen sayfalarda kalan açık metni de temizler

    def kaldir(self):
        with self.db:
            for tablo, alanlar in ALANLAR.items():
                self.db.execute(f"DROP TRIGGER IF EXISTS sifre_{tablo}_ekle")
                self.db.execute(f"DROP TRIGGER IF EXISTS sifre_{tablo}_yaz")
                self.db.execute(f"UPDATE {tablo} SET " + ", ".join(f"{a}=metin_coz({a})" for a in alanlar))
            self.db.execute("DELETE FROM ayar WHERE ad='sifre'")
        self.bilgi = self.anahtar = None
