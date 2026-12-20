"""Tek sohbet, değişebilen asistan. Geçilen asistan yalnızca görmediği mesajları alır; geri dönülünce
kendi oturumunu sürdürür. durum() saklanıp Sohbet(kok, durum=...) ile geri açılabilir."""
from . import ADAPTORLER, oturum_ac

BAGLAM = 12000  # geçişte aktarılan en fazla karakter


class Sohbet:
    def __init__(self, kok, ajan=None, mod="sor", durum=None, secenekler=None, **ortak):
        durum = durum or {}
        self.secenekler = secenekler or {}  # {asistan: {"model": ..., "efor": ...}}
        self.kok, self.ortak = kok, ortak
        self.gecmis = [tuple(k) for k in durum.get("gecmis", [])]  # ("kullanici" | asistan, metin)
        self.kimlikler = dict(durum.get("kimlikler", {}))
        self.gorulen = dict(durum.get("gorulen", {}))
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

    def baglam(self):
        yeni = self.gecmis if self.oturum.DURUMSUZ else self.gecmis[self.gorulen.get(self.ajan, 0):]
        if not yeni:
            return ""
        adlar = {a: s.BASLIK for a, s in ADAPTORLER.items()} | {"kullanici": "Kullanıcı"}
        metin = "\n\n".join(f"{adlar.get(kim, kim)}: {m}" for kim, m in yeni)
        if len(metin) > BAGLAM:
            metin = "(Baş kısmı kısaltıldı.)\n" + metin[-BAGLAM:]
        return ("Bu sohbeti başka bir asistandan devralıyorsun. Aşağıdaki geçmiş bilgi içindir. "
                "Dosyaların güncel halini kendin kontrol et.\n\n<gecmis>\n" + metin + "\n</gecmis>")

    def yanitla(self, izin, kabul):
        self.oturum.yanitla(izin, kabul)

    def durdur(self):
        self.oturum.durdur()

    def durum(self):
        return {"ajan": self.ajan, "mod": self.mod, "gecmis": [list(k) for k in self.gecmis],
                "kimlikler": dict(self.kimlikler), "gorulen": dict(self.gorulen)}

    def kapat(self):
        if self.oturum:
            self.oturum.kapat()
