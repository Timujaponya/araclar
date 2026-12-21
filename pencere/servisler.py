"""Açılışta arka plan servislerini (Ollama vb.) sessizce başlatır, kapanışta kendi başlattıklarını durdurur."""
from __future__ import annotations

import http.client
import os
import shutil
import subprocess
import threading
import time

from asistanlar import ollama
from baglanti import gizli_surec_secenekleri

from .sohbet_ek import sureci_bitir

OLLAMA_ADRES = ("127.0.0.1", 11434)


def ollama_acik(adres=OLLAMA_ADRES, sure: float = 1.5) -> bool:
    """Yerel Ollama HTTP uç noktası yanıt veriyor mu?"""
    bag = http.client.HTTPConnection(adres[0], adres[1], timeout=sure)
    try:
        bag.request("GET", "/api/tags")
        with bag.getresponse() as yanit:
            return yanit.status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        bag.close()


def _ollama_komutu() -> str | None:
    komut = ollama.komut()
    return komut if os.path.isabs(komut) and os.path.isfile(komut) else shutil.which(komut)


class ServisYoneticisi:
    """Zorunlu olmayan arka plan servislerini açılışta başlatır; başlatılamazsa uyarı üretir."""

    def __init__(self, ollama_bekleme: float = 6.0):
        self.ollama_bekleme = ollama_bekleme
        self._kilit = threading.Lock()
        self._kapaniyor = threading.Event()
        self._surecler: dict[str, subprocess.Popen] = {}
        self._durumlar: dict[str, dict] = {}
        self._bildir = lambda _liste: None

    def durum(self) -> list[dict]:
        with self._kilit:
            return [dict(v) for v in self._durumlar.values()]

    def uyarilar(self) -> list[dict]:
        return [s for s in self.durum() if s.get("durum") == "uyari"]

    def _yaz(self, ad: str, baslik: str, durum: str, mesaj: str = "", zorunlu: bool = False) -> dict:
        kayit = {"ad": ad, "baslik": baslik, "durum": durum, "mesaj": mesaj, "zorunlu": zorunlu}
        with self._kilit:
            self._durumlar[ad] = kayit
        self._bildir(self.durum())
        return kayit

    def baslat_arkaplanda(self, guvenli: bool = False, tarayici_acik: bool = False, bildir=None) -> threading.Thread:
        """Pencereyi bekletmeden servisleri ayrı iş parçacığında hazırlar."""
        if bildir is not None:
            self._bildir = bildir

        def calis():
            self.ollama_baslat()
            if tarayici_acik and not guvenli:
                self._tarayici_denetle()

        ip = threading.Thread(target=calis, daemon=True, name="servis-baslat")
        ip.start()
        return ip

    def _tarayici_denetle(self) -> dict:
        if shutil.which("npx"):
            return self._yaz("tarayici", "Ortak tarayıcı", "hazir", "Hazır.")
        return self._yaz("tarayici", "Ortak tarayıcı", "uyari",
                         "Node.js (npx) bulunamadı; ortak tarayıcı başlatılamadı.")

    def ollama_baslat(self) -> dict:
        """Ollama çalışmıyorsa arka planda `ollama serve` başlatır."""
        if self._kapaniyor.is_set():
            return self._yaz("ollama", "Ollama", "kapali", "")
        if ollama_acik():
            return self._yaz("ollama", "Ollama", "hazir", "Çalışıyor.")
        yol = _ollama_komutu()
        if not yol:
            return self._yaz("ollama", "Ollama", "uyari",
                             "Ollama kurulu değil; yerel AI kullanılamaz.")
        self._yaz("ollama", "Ollama", "baslatiliyor", "Arka planda başlatılıyor…")
        ek = (gizli_surec_secenekleri(alt_surec=True) if os.name == "nt"
              else {"start_new_session": True})
        try:
            surec = subprocess.Popen([yol, "serve"], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **ek)
        except OSError as hata:
            return self._yaz("ollama", "Ollama", "uyari",
                             f"Ollama başlatılamadı: {hata}")
        son = time.monotonic() + self.ollama_bekleme
        while time.monotonic() < son and not self._kapaniyor.is_set():
            if ollama_acik(sure=0.8):
                with self._kilit:
                    if self._kapaniyor.is_set():
                        sureci_bitir(surec)
                        return self._yaz("ollama", "Ollama", "kapali", "")
                    eski = self._surecler.pop("ollama", None)
                    self._surecler["ollama"] = surec
                if eski and eski is not surec:
                    sureci_bitir(eski)
                return self._yaz("ollama", "Ollama", "baslatildi", "Arka planda başlatıldı.")
            if surec.poll() is not None:
                break
            time.sleep(0.25)
        sureci_bitir(surec)
        if self._kapaniyor.is_set():
            return self._yaz("ollama", "Ollama", "kapali", "")
        if ollama_acik(sure=0.8):  # başka bir süreç bu arada ayağa kaldırdıysa
            return self._yaz("ollama", "Ollama", "hazir", "Çalışıyor.")
        return self._yaz("ollama", "Ollama", "uyari",
                         "Ollama arka plan servisi başlatılamadı; yerel AI kullanılamaz.")

    def servis_baslat(self, ad: str) -> dict:
        if ad == "ollama":
            return self.ollama_baslat()
        raise ValueError("Bilinmeyen servis.")

    def kapat(self) -> None:
        """Yalnızca bu yöneticinin başlattığı arka plan servislerini kapatır."""
        self._kapaniyor.set()
        with self._kilit:
            surecler = list(self._surecler.values())
            self._surecler.clear()
        for surec in surecler:
            sureci_bitir(surec)
