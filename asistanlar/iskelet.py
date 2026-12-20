"""Yeni bir asistan adaptörü yazmak için başlangıç iskeleti (C97).

Kullanım:
1. Bu dosyayı `asistanlar/<ad>.py` olarak kopyala ve sınıf adını değiştir.
2. `BASLIK`, `KOMUT`, `KIPLER` ve `DENENEN` alanlarını doldur.
3. `baslat`, `tur`, `izin_gonder` ve `durdur_gonder` yöntemlerini uygula.
4. Yeni sınıfı `asistanlar/__init__.py` içindeki `ADAPTORLER` sözlüğüne ekle.
"""
from .temel import Izin, Kota, Oturum, Secenek


class IskeletOturum(Oturum):
    """Örnek adaptör iskeleti; doğrudan gerçek süreç başlatmaz."""
    BASLIK = "Örnek Asistan"
    KISA = "Örnek"
    KOMUT = "ornek-cli"
    DENENEN = "0.1.0"
    KIPLER = {"planla": "plan", "sor": "ask", "duzenle": "edit"}
    SECENEKLER = {
        "efor": Secenek("Düşünme düzeyi", ("dusuk", "orta", "yuksek")),
    }

    def baslat(self):
        """Asistan sürecini veya bağlantısını burada başlat."""
        self.kimlik = self.kimlik or "iskelet-1"

    def tur(self, mesaj):
        """Mesajı gönder ve ortak olayları üret: ('metin', str), ('izin', Izin), ('kota', [Kota]), ('bitti', str)."""
        yield "metin", f"[İskelet] Alındı: {mesaj}"
        yield "kota", [Kota("Günlük", 0)]

    def izin_gonder(self, izin: Izin, kabul: bool):
        """Kullanıcının onay/ret kararını asistana ilet."""
        self.son_karar = (izin.baslik, kabul)

    def durdur_gonder(self):
        """Çalışan yanıtı durdurma sinyali gönder."""
        self.durduruldu = True
