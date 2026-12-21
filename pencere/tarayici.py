"""Bütün asistanların ortak kullandığı tarayıcı: Microsoft'un @playwright/mcp sunucusu.

Kişisel oturumların açık olmadığı kendi profiliyle çalışır. İlk kullanımda npx ile indirilir, Node gerekir.
"""
import os
import shutil
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

from baglanti import gizli_surec_secenekleri

AD = "tarayici"
PAKET = "@playwright/mcp@0.0.88"
RESIMLER = (".png", ".jpeg", ".jpg")


class Tarayici:
    def __init__(self, klasor):
        self.klasor = Path(klasor)
        self.cikti = self.klasor / "tarayici-cikti"
        self.surec = self.adres = None
        self.kilit = threading.Lock()

    def ac(self):
        """Sunucuyu gerekirse başlatır, adresini döndürür."""
        with self.kilit:
            if self.surec and self.surec.poll() is None:
                return self.adres
            npx = shutil.which("npx")
            if not npx:
                raise RuntimeError("Tarayıcı için Node.js gerekli. Node.js'i kur ya da Tarayıcı seçeneğini kapat.")
            self.cikti.mkdir(parents=True, exist_ok=True)
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            komut = [npx, "-y", PAKET, "--port", str(port), "--shared-browser-context",
                     "--user-data-dir", str(self.klasor / "tarayici-profili"), "--output-dir", str(self.cikti)]
            if os.name == "nt":
                komut += ["--browser", "msedge"]
            self.surec = subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          start_new_session=os.name != "nt", **gizli_surec_secenekleri(alt_surec=True))
            self.adres = f"http://localhost:{port}/mcp"
            son = time.monotonic() + 120  # ilk seferde paket indirilir
            while time.monotonic() < son and self.surec.poll() is None:
                try:
                    socket.create_connection(("localhost", port), timeout=1).close()
                    return self.adres
                except OSError:
                    time.sleep(0.3)
            self._kapat()
            raise RuntimeError("Tarayıcı başlatılamadı. İnternet bağlantını kontrol et ya da Tarayıcı seçeneğini kapat.")

    def goruntuler(self):
        if not self.cikti.is_dir():
            return set()
        return {p for p in self.cikti.rglob("*") if p.suffix.lower() in RESIMLER}

    def _kapat(self):
        surec, self.surec = self.surec, None
        if not surec or surec.poll() is not None:
            return
        try:  # npx alt süreç açar; ağacın tamamı kapanmalı
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(surec.pid)], capture_output=True, timeout=10,
                               **gizli_surec_secenekleri())
            else:
                os.killpg(surec.pid, signal.SIGTERM)
            surec.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            surec.kill()

    def kapat(self):
        with self.kilit:
            self._kapat()
