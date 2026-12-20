"""Pencerenin yerel sunucusu ve açılışı. Yalnızca standart kütüphane.

Yalnızca 127.0.0.1'i dinler. Her istek, açılışta üretilen anahtarı X-Anahtar başlığında taşır; anahtar
adresin # bölümünden geldiği için sunucu kayıtlarına ve başka sitelere gitmez.
"""
import argparse
import http.client
import json
import os
import queue
import secrets
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from baglanti import ozel_klasor

from .merkez import Hata, Merkez
from .tepsi import SistemTepsisi

WEB = Path(__file__).resolve().parent / "web"
DOSYALAR = {"/": ("index.html", "text/html"), "/pencere.css": ("pencere.css", "text/css"),
            "/pencere.js": ("pencere.js", "text/javascript"), "/en.js": ("en.js", "text/javascript")}
BASLIKLAR = {"Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                                        "img-src 'self' data: blob:; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
             "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
# Eklenti kendi yalıtılmış çerçevesinde çalışır: ağa, pencerenin anahtarına ve sayfasına erişemez.
EKLENTI_CSP = ("sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
               "frame-ancestors 'self'")
KAPANMA = 10       # pencere kapandıktan sonra sunucunun beklediği süre
EN_COK_BEKLEME = 3600  # penceresiz kalan tur en çok bu kadar sürer
EN_BUYUK_ISTEK = 15_000_000  # 10 MB ek, base64 ile


class Sunucu(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # Windows'ta aynı portu başka sürecin de almasına izin verirdi

    def __init__(self, merkez, port=0):
        self.merkez, self.anahtar = merkez, secrets.token_urlsafe(32)
        self.pencere, self.son = 0, time.monotonic()
        self.sayac = threading.Lock()
        self.cikis, self.tepsi, self.ac = threading.Event(), None, lambda: None
        super().__init__(("127.0.0.1", port), Istek)
        self.adres = f"127.0.0.1:{self.server_port}"

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # pencere kapandı
            super().handle_error(request, client_address)

    def pencere_say(self, fark):
        with self.sayac:
            self.pencere += fark
            self.son = time.monotonic()

    def bekle(self):
        """Pencere kapanınca döner. Çalışan tur varsa bitmesini bekler; bu sırada pencere yeniden açılabilir."""
        while not self.cikis.wait(0.5):
            if self.tepsi_denetle():
                self.son = time.monotonic()
                continue
            gecen = time.monotonic() - self.son
            if not self.pencere and gecen > KAPANMA and (not self.merkez.mesgul() or gecen > EN_COK_BEKLEME):
                return


    def tepsi_denetle(self):
        """Ayar açıksa simgeyi gösterir ve durumunu günceller. Simge varken pencere kapansa da sunucu çalışır."""
        if not self.merkez.tepside:
            if self.tepsi:
                self.tepsi.kapat()
                self.tepsi = None
            return False
        if not self.tepsi:
            self.tepsi = SistemTepsisi("Araçlar", lambda: self.ac(), self.cikis.set)
            self.tepsi.baslat()
        bekleyen = sum(bool(c.bekleyen) for c in list(self.merkez.canlilar.values()))
        self.tepsi.durum_guncelle(f"{bekleyen} onay bekliyor" if bekleyen else "çalışıyor" if self.merkez.mesgul() else "hazır")
        return self.tepsi.etkin


class Istek(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *_):
        pass

    def yanit(self, kod, govde=b"", tur="application/json", csp=None):
        self.send_response(kod)
        for ad, deger in {**BASLIKLAR, **({"Content-Security-Policy": csp} if csp else {})}.items():
            self.send_header(ad, deger)
        self.send_header("Content-Type", tur + "; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def json(self, kod, veri):
        self.yanit(kod, json.dumps(veri, ensure_ascii=False).encode("utf-8"))

    def izinli(self, anahtarli=True):
        """Host denetimi, adı 127.0.0.1'e çözülen yabancı siteleri (DNS rebinding) durdurur."""
        kaynak = self.headers.get("Origin")
        tamam = self.headers.get("Host") == self.server.adres and kaynak in (None, f"http://{self.server.adres}")
        if tamam and anahtarli:
            tamam = secrets.compare_digest(self.headers.get("X-Anahtar", "").encode(), self.server.anahtar.encode())
        if not tamam:
            self.close_connection = True
            self.json(403, {"hata": "İzin yok."})
        return tamam

    def do_GET(self):
        if self.path == "/olaylar":
            if self.izinli():
                self.olaylar()
        elif self.path.startswith("/eklenti/"):
            if self.izinli(anahtarli=False):
                sayfa = self.server.merkez.eklenti_sayfasi(self.path[9:])
                self.yanit(200 if sayfa else 404, sayfa or b"", "text/html", EKLENTI_CSP)
        elif self.izinli(anahtarli=False):
            if self.path in DOSYALAR:
                ad, tur = DOSYALAR[self.path]
                self.yanit(200, (WEB / ad).read_bytes(), tur)
            else:
                self.yanit(404)

    def do_POST(self):
        if not self.izinli():
            return
        try:
            boy = int(self.headers.get("Content-Length", ""))
            if not 0 <= boy <= EN_BUYUK_ISTEK:
                raise ValueError
            istek = json.loads(self.rfile.read(boy) or b"{}")
            if self.path != "/islem" or not isinstance(istek, dict) or not isinstance(istek.get("veri", {}), dict):
                raise ValueError
        except ValueError:
            self.close_connection = True
            return self.json(400, {"hata": "İstek anlaşılamadı."})
        try:
            kod, sonuc = 200, {"veri": self.server.merkez.islem(istek.get("islem"), istek.get("veri", {}))}
        except Hata as hata:
            kod, sonuc = 409, {"hata": str(hata)}
        except Exception as hata:
            kod, sonuc = 500, {"hata": f"Beklenmeyen hata: {hata}"}
        self.json(kod, sonuc)

    def olaylar(self):
        """Satır satır JSON akışı. Boş satır bağlantının açık olduğunu denetler."""
        self.close_connection = True
        kuyruk = self.server.merkez.abone()
        self.server.pencere_say(1)
        try:
            self.send_response(200)
            for ad, deger in BASLIKLAR.items():
                self.send_header(ad, deger)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b"\n")
            while True:
                try:
                    satir = json.dumps(kuyruk.get(timeout=3), ensure_ascii=False).encode("utf-8")
                except queue.Empty:
                    satir = b""
                self.wfile.write(satir + b"\n")
        except OSError:
            pass
        finally:
            self.server.merkez.ayril(kuyruk)
            self.server.pencere_say(-1)


# --- açılış ------------------------------------------------------------------

def tarayici_bul():
    adaylar = [Path(k) / "Microsoft/Edge/Application/msedge.exe" for k in
               (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA"),
                "/mnt/c/Program Files (x86)", "/mnt/c/Program Files") if k]
    return next((str(a) for a in adaylar if a.is_file()), None) or next(
        filter(None, map(shutil.which, ("msedge", "microsoft-edge", "google-chrome", "chromium"))), None)


def pencere_ac(url, klasor):
    tarayici = tarayici_bul()
    if tarayici:
        komut = [tarayici, f"--app={url}", "--window-size=1240,820", "--no-first-run", "--no-default-browser-check"]
        if not tarayici.startswith("/mnt/"):  # kendi profili: kullanıcının sekmeleri ve eklentileri karışmaz
            komut.append(f"--user-data-dir={klasor / 'pencere-profili'}")
        try:
            subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            pass
    return webbrowser.open(url)


def acik_pencere(kayit):
    """Çalışan sunucunun adresi; yoksa None."""
    try:
        bilgi = json.loads(kayit.read_text("utf-8"))
        b = http.client.HTTPConnection("127.0.0.1", bilgi["port"], timeout=3)
        try:
            b.request("POST", "/islem", json.dumps({"islem": "liste"}), {"X-Anahtar": bilgi["anahtar"]})
            tamam = b.getresponse().status in (200, 409)  # 409: sohbetler kilitli ama pencere açık
        finally:
            b.close()
        return f"http://127.0.0.1:{bilgi['port']}/#{bilgi['anahtar']}" if tamam else None
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return None


def kayit_yaz(kayit, veri):
    gecici = kayit.with_suffix(".gecici")
    gecici.unlink(missing_ok=True)
    with os.fdopen(os.open(gecici, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(veri, f)
    os.replace(gecici, kayit)


def main(args=None):
    p = argparse.ArgumentParser(prog="araclar sohbet", description="Sohbet penceresini açar.")
    p.add_argument("--adres", action="store_true", help="pencere açma, yalnızca adresi yaz")
    p.add_argument("--guvenli", action="store_true", help="ek MCP sunucuları ve tarayıcı olmadan güvenli açılış")
    a = p.parse_args(args)
    try:
        klasor = ozel_klasor(Path.home() / ".config" / "araclar")
        kayit = klasor / "pencere.json"
        # Merkez açılışta çalışan turları yarım sayar. Adres denetimi tek
        # başına yeterli değil. Ayrı dosyadaki kilit süreç ölünce de kalkar.
        with closing(sqlite3.connect(klasor / "pencere.kilit", timeout=0)) as kilit:
            try:
                kilit.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as hata:
                if "locked" not in str(hata):
                    raise
                son = time.monotonic() + 2
                while True:
                    url = acik_pencere(kayit)
                    if url:
                        print(url) if a.adres else pencere_ac(url, klasor)
                        return 0
                    if time.monotonic() >= son:
                        break
                    time.sleep(0.1)
                print("Sohbet zaten çalışıyor. Birkaç saniye sonra tekrar dene.", file=sys.stderr)
                return 1
            # Önceki sürümler kilit kullanmadan çalışıyor olabilir.
            url = acik_pencere(kayit)
            if url:
                print(url) if a.adres else pencere_ac(url, klasor)
                return 0
            return calistir(klasor, kayit, a.adres, guvenli=a.guvenli)
    except (RuntimeError, OSError, sqlite3.Error, ValueError) as hata:
        print(f"Sohbet açılamadı. {hata}", file=sys.stderr)
        return 1


def calistir(klasor, kayit, adres, guvenli=False):
    merkez = Merkez(klasor, guvenli=guvenli)
    sunucu = Sunucu(merkez)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    if gun := merkez.ayar_oku()["saklama_gun"]:
        merkez.eski_sohbetleri_temizle(gun)
    kayit_yaz(kayit, {"port": sunucu.server_port, "anahtar": sunucu.anahtar})
    url = f"http://{sunucu.adres}/#{sunucu.anahtar}"
    sunucu.ac = lambda: pencere_ac(url, klasor)
    merkez.telefon.acilista()
    try:
        if adres or not pencere_ac(url, klasor):
            print(f"Sohbet bu adreste açık: {url}", flush=True)
        else:
            print("Sohbet penceresi açıldı. Pencereyi kapatınca bu komut da biter.", flush=True)
        sunucu.son = time.monotonic() + 20  # tarayıcının açılmasına süre tanı
        sunucu.bekle()
    except KeyboardInterrupt:
        pass
    finally:
        kayit.unlink(missing_ok=True)
        if sunucu.tepsi:
            sunucu.tepsi.kapat()
        sunucu.shutdown()
        merkez.kapat()
        sunucu.server_close()
    return 0
