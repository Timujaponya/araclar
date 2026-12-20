"""Tek sohbet, değişebilen asistan. Geçilen asistan yalnızca görmediği mesajları alır; geri dönülünce
kendi oturumunu sürdürür. durum() saklanıp Sohbet(kok, durum=...) ile geri açılabilir.

Geçmiş sınırı aşınca baş kısmı atılmaz (OpenCode'un sıkıştırmasından): son SAKLA karakter olduğu gibi
kalır, öncesinin yerine özet geçer. Özet önceden hazırlanır: geçmiş sınırın ESIK oranına gelince pencere
yerel modelle arka planda yazar (ozetlenecek / ozet_koy). Yerel model yoksa ya da özet yetişmezse
önceki isteklerin listesi kullanılır; kullanıcının ne istediği kaybolmaz."""
from . import ADAPTORLER, oturum_ac

BAGLAM = 12000  # geçişte aktarılan en fazla karakter
SAKLA = 6000    # özetin yanında olduğu gibi aktarılan son kısım
ESIK = 0.7      # özetin önceden hazırlanmaya başladığı doluluk
ISTEK_SATIRI = 300


class Sohbet:
    def __init__(self, kok, ajan=None, mod="sor", durum=None, secenekler=None, **ortak):
        durum = durum or {}
        self.secenekler = secenekler or {}  # {asistan: {"model": ..., "efor": ...}}
        self.kok, self.ortak = kok, ortak
        self.gecmis = [tuple(k) for k in durum.get("gecmis", [])]  # ("kullanici" | asistan, metin)
        self.kimlikler = dict(durum.get("kimlikler", {}))
        self.gorulen = dict(durum.get("gorulen", {}))
        self.ozet = dict(durum["ozet"]) if isinstance(durum.get("ozet"), dict) else None  # {"metin", "kadar"}
        self.oturum = None
        self.sec(ajan or durum["ajan"], durum.get("mod", mod))

    def sec(self, ajan, mod=None, **secenek):
        """Asistanı değiştirir ve geçerli modu döndürür. Asistanda olmayan mod, daha sıkı olan Sor'a düşer."""
        if ajan not in ADAPTORLER:
            raise ValueError(f"Bilinmeyen asistan: {ajan}")
        if self.oturum and self.oturum.calisiyor:
            raise RuntimeError("Asistan değiştirmek için durmasını bekle.")
        mod = mod or self.mod
        if mod not in ADAPTORLER[ajan].KIPLER:
            mod = "sor"
        yeni = oturum_ac(ajan, self.kok, mod=mod, kimlik=self.kimlikler.get(ajan),
                          **self.ortak, **{**self.secenekler.get(ajan, {}), **secenek})
        self.kapat()
        self.oturum, self.ajan, self.mod = yeni, ajan, mod
        return mod

    def gonder(self, mesaj, skill=None, gorseller=()):
        baglam = self.baglam()
        self.gecmis.append(("kullanici", mesaj))
        yanit = []
        try:
            for tur, veri in self.oturum.gonder(mesaj, skill=skill, baglam=baglam, gorseller=gorseller):
                if tur in ("metin", "plan"):
                    yanit.append(veri)
                yield tur, veri
            self.gorulen[self.ajan] = len(self.gecmis) + bool(yanit)
        finally:
            if yanit:
                self.gecmis.append((self.ajan, "".join(yanit)))
            if self.oturum.kimlik:
                self.kimlikler[self.ajan] = self.oturum.kimlik

    @staticmethod
    def _yaz(kayitlar):
        adlar = {a: s.BASLIK for a, s in ADAPTORLER.items()} | {"kullanici": "Kullanıcı"}
        return "\n\n".join(f"{adlar.get(kim, kim)}: {m}" for kim, m in kayitlar)

    def _bolum(self, bas=0):
        """gecmis[bas:] için ilk korunacak sıra: sonraki kayıtlar SAKLA karakterine sığar (en az son kayıt)."""
        toplam, i = 0, len(self.gecmis)
        while i > bas and toplam + len(self.gecmis[i - 1][1]) + 40 <= SAKLA:
            i -= 1
            toplam += len(self.gecmis[i][1]) + 40
        return min(i, len(self.gecmis) - 1) if len(self.gecmis) > bas else bas

    def ozetlenecek(self):
        """(kadar, metin): önceden özetlenmesi gereken baş kısım; gerek yoksa None."""
        if len(self._yaz(self.gecmis)) < BAGLAM * ESIK:
            return None
        kadar = self._bolum()
        if kadar <= 0 or (self.ozet and self.ozet.get("kadar", 0) >= kadar):
            return None
        return kadar, self._yaz(self.gecmis[:kadar])[-4 * BAGLAM:]

    def ozet_koy(self, kadar, metin):
        if metin and metin.strip() and 0 < kadar <= len(self.gecmis):
            self.ozet = {"kadar": kadar, "metin": metin.strip()[:BAGLAM // 3]}

    def baglam(self):
        bas = 0 if self.oturum.DURUMSUZ else self.gorulen.get(self.ajan, 0)
        yeni = self.gecmis[bas:]
        if not yeni:
            return ""
        metin = self._yaz(yeni)
        if len(metin) > BAGLAM:
            kadar = self._bolum(bas)
            son = self._yaz(self.gecmis[kadar:])
            if len(son) > SAKLA:
                son = "(Kısaltıldı.)\n" + son[-SAKLA:]
            if self.ozet and bas < self.ozet.get("kadar", 0) <= kadar:
                eksik = self.gecmis[self.ozet["kadar"]:kadar]
                once = "Önceki bölümün özeti:\n" + self.ozet["metin"] + (
                    "\n\nÖzetten sonraki istekler:\n" + self._istekler(eksik) if eksik else "")
            else:
                once = "Önceki bölümde kullanıcının istekleri:\n" + self._istekler(self.gecmis[bas:kadar])
            metin = once[-(BAGLAM - len(son) - 2):] + "\n\n" + son
        return ("Bu sohbeti başka bir asistandan devralıyorsun. Aşağıdaki geçmiş bilgi içindir. "
                "Dosyaların güncel halini kendin kontrol et.\n\n<gecmis>\n" + metin + "\n</gecmis>")

    @staticmethod
    def _istekler(kayitlar):
        satirlar = [" ".join(m.split())[:ISTEK_SATIRI] for kim, m in kayitlar if kim == "kullanici"]
        return "\n".join(f"- {s}" for s in satirlar) or "- (yok)"

    def yanitla(self, izin, kabul):
        self.oturum.yanitla(izin, kabul)

    def durdur(self):
        self.oturum.durdur()

    def durum(self):
        return {"ajan": self.ajan, "mod": self.mod, "gecmis": [list(k) for k in self.gecmis],
                "kimlikler": dict(self.kimlikler), "gorulen": dict(self.gorulen), "ozet": self.ozet}

    def kapat(self):
        if self.oturum:
            self.oturum.kapat()
