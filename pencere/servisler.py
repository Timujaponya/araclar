"""Açılışta arka plan servislerini (Ollama vb.) sessizce başlatır, kapanışta kendi başlattıklarını durdurur."""
from __future__ import annotations

import http.client
import json
import os
import shutil
import subprocess
import threading
import time
from concurrent.futures import Future

from asistanlar import ollama
from baglanti import gizli_surec_secenekleri
from cli_yolu import cli_yolu

from .sohbet_ek import sureci_bitir

OLLAMA_ADRES = ollama.ADRES


def ollama_acik(adres=None, sure: float = 1.5) -> bool:
    """Yerel Ollama HTTP uç noktası yanıt veriyor mu?"""
    adres = adres or OLLAMA_ADRES
    bag = http.client.HTTPConnection(adres[0], adres[1], timeout=sure)
    try:
        bag.request("GET", "/api/tags")
        with bag.getresponse() as yanit:
            if yanit.status != 200:
                return False
            veri = json.load(yanit)
            return isinstance(veri, dict) and isinstance(veri.get("models"), list)
    except (OSError, ValueError, http.client.HTTPException):
        return False
    finally:
        bag.close()


def _ollama_komutu() -> str | None:
    return cli_yolu(ollama.ADAPTOR.KOMUT)


def olume_bagla(surec):
    """Windows'ta süreci bu uygulamanın ömrüne bağlar: uygulama çökse ya da zorla kapatılsa da süreç ağacı kapanır.
    Dönen iş nesnesi tutamağı uygulama yaşadığı sürece açık kalmalı; bağlanamazsa ya da Windows değilse None."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes as w

    class Sinirlar(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [("sure", ctypes.c_int64 * 2), ("LimitFlags", w.DWORD), ("kume", ctypes.c_size_t * 2),
                    ("ActiveProcessLimit", w.DWORD), ("Affinity", ctypes.c_size_t), ("PriorityClass", w.DWORD),
                    ("SchedulingClass", w.DWORD), ("IoInfo", ctypes.c_uint64 * 6), ("bellek", ctypes.c_size_t * 4)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = w.HANDLE, [w.LPVOID, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.CloseHandle.argtypes = [w.HANDLE]
    is_ = k.CreateJobObjectW(None, None)
    if not is_:
        return None
    sinir = Sinirlar(LimitFlags=0x2000)  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    try:
        if (k.SetInformationJobObject(is_, 9, ctypes.byref(sinir), ctypes.sizeof(sinir))
                and k.AssignProcessToJobObject(is_, int(surec._handle))):
            return is_
    except (AttributeError, TypeError, ValueError):
        pass
    k.CloseHandle(is_)
    return None


class ServisYoneticisi:
    """Zorunlu olmayan arka plan servislerini açılışta başlatır; başlatılamazsa uyarı üretir."""

    def __init__(self, ollama_bekleme: float = 45.0):
        self.ollama_bekleme = ollama_bekleme
        self._kilit = threading.Lock()
        self._baslatma: Future | None = None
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
        """Açılış, manuel deneme ve ilk model isteği aynı başlatma sonucunu bekler."""
        with self._kilit:
            bekleyen = self._baslatma
            if bekleyen is None:
                self._baslatma = Future()
        if bekleyen is not None:
            return bekleyen.result()
        try:
            sonuc = self._ollama_hazirla()
        except Exception as hata:
            self._baslatma.set_exception(hata)
            raise
        else:
            self._baslatma.set_result(sonuc)
            return sonuc
        finally:
            with self._kilit:
                self._baslatma = None

    def _ollama_hazirla(self) -> dict:
        def durum(hal, mesaj=""):
            return self._yaz("ollama", "Ollama", hal, mesaj)

        if self._kapaniyor.is_set():
            return durum("kapali")
        if ollama_acik(sure=0.8):
            with self._kilit:
                son = self._durumlar.get("ollama")
                if son and son["durum"] in ("hazir", "baslatildi"):
                    return dict(son)
            return durum("hazir", "Çalışıyor.")
        yol = _ollama_komutu()
        if not yol:
            return durum("uyari", "Ollama kurulu değil; yerel AI kullanılamaz.")
        durum("baslatiliyor", "Arka planda başlatılıyor…")
        with self._kilit:
            surec = self._surecler.get("ollama")
        if not surec or surec.poll() is not None:
            if self._kapaniyor.is_set():
                return durum("kapali")
            ek = (gizli_surec_secenekleri(alt_surec=True) if os.name == "nt"
                  else {"start_new_session": True})
            # Yalnızca başlattığımız süreç, adaptörün kullandığı yerel adreste dinlesin.
            ortam = {**os.environ, "OLLAMA_HOST": f"{OLLAMA_ADRES[0]}:{OLLAMA_ADRES[1]}"}
            try:
                surec = subprocess.Popen([yol, "serve"], stdin=subprocess.DEVNULL, env=ortam,
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **ek)
            except OSError as hata:
                return durum("uyari", f"Ollama başlatılamadı: {hata}")
            olume_bagla(surec)  # tutamak bilerek kapatılmaz: uygulama nasıl biterse bitsin Ollama da kapanır
            with self._kilit:
                kapaniyor = self._kapaniyor.is_set()
                if not kapaniyor:
                    self._surecler["ollama"] = surec
            if kapaniyor:
                sureci_bitir(surec)
                return durum("kapali")

        son = time.monotonic() + self.ollama_bekleme
        while not self._kapaniyor.is_set():
            if ollama_acik(sure=0.8):
                if self._kapaniyor.is_set():
                    return durum("kapali")
                return durum("baslatildi", "Arka planda başlatıldı.")
            kod = surec.poll()
            if kod is not None:
                with self._kilit:
                    self._surecler.pop("ollama", None)
                if ollama_acik(sure=0.8):
                    return durum("hazir", "Çalışıyor.")
                return durum("uyari", f"Ollama başlatılırken kapandı (çıkış kodu {kod}).")
            if time.monotonic() >= son:
                # Yavaş başlayan süreci öldürme. Sonraki deneme aynı süreci kontrol eder.
                return durum("uyari", "Ollama hâlâ hazırlanıyor. Biraz sonra bağlantıyı tekrar kontrol et.")
            self._kapaniyor.wait(0.25)
        return durum("kapali")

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
