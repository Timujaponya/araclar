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
from .mobil import Eslesme, serve_baslat, surec_bitir, tailscale_bul, telefon_islemi
from .servisler import ServisYoneticisi
from .tepsi import SistemTepsisi, ico_baytlari, pencere_simgesini_netlestir, png_baytlari

WEB = Path(__file__).resolve().parent / "web"
DOSYALAR = {"/": ("index.html", "text/html"), "/pencere.css": ("pencere.css", "text/css"),
            "/pencere.js": ("pencere.js", "text/javascript"), "/en.js": ("en.js", "text/javascript"),
            "/favicon.ico": ("araclar.ico", "image/x-icon"),
            "/araclar-32.png": ("araclar-32.png", "image/png"), "/araclar-48.png": ("araclar-48.png", "image/png"),
            "/araclar-64.png": ("araclar-64.png", "image/png"), "/araclar-256.png": ("araclar-256.png", "image/png")}
_SIMGE_ONBELLEK: dict[str, bytes] = {}
BASLIKLAR = {"Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                                        "img-src 'self' data: blob:; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
             "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
# Eklenti kendi yalıtılmış çerçevesinde çalışır: ağa, pencerenin anahtarına ve sayfasına erişemez.
EKLENTI_CSP = ("sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; "
               "frame-ancestors 'self'")
KAPANMA = 10       # pencere kapandıktan sonra sunucunun beklediği süre
BILDIRIM_BEKLEME = 3  # sayfa yenilenince "arkada çalışıyor" bildirimi çıkmasın
EN_COK_BEKLEME = 3600  # penceresiz kalan tur en çok bu kadar sürer
EN_BUYUK_ISTEK = 15_000_000  # 10 MB ek, base64 ile


class Sunucu(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # Windows'ta aynı portu başka sürecin de almasına izin verirdi

    def __init__(self, merkez, port=0):
        self.merkez, self.anahtar = merkez, secrets.token_urlsafe(32)
        self.pencere, self.son = 0, time.monotonic()
        self.sayac = threading.Lock()
        self.pencere_vardi, self.kapandi, self.bildirilen = False, None, set()
        self.mobil_kilit = threading.Lock()
        self.mobil = None
        self.cikis, self.tepsi, self.ac = threading.Event(), None, lambda: None
        super().__init__(("127.0.0.1", port), Istek)
        self.adres = f"127.0.0.1:{self.server_port}"

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # pencere kapandı
            super().handle_error(request, client_address)

    def mobil_islem(self, ad):
        with self.mobil_kilit:
            if self.mobil and (ad == "mobil_kapat" or not self.pencere
                               or self.merkez.kasa.kilitli or not self.mobil.etkin()):
                self.mobil.kapat()
                self.mobil = None
            if ad == "mobil_ac" and not self.mobil:
                if self.merkez.kasa.kilitli:
                    raise Hata("Önce bilgisayarda sohbet kilidini aç.")
                if not self.pencere:
                    raise Hata("Masaüstü penceresinin bağlantısını bekle.")
                self.mobil = MobilSunucu(self.merkez)
            if not self.mobil:
                return {"acik": False}
            return {"acik": True, "adres": self.mobil.kaynak, "kod": self.mobil.eslesme.kod}

    def server_close(self):
        with self.mobil_kilit:
            if self.mobil:
                self.mobil.kapat()
                self.mobil = None
        super().server_close()

    def pencere_say(self, fark):
        with self.sayac:
            self.pencere += fark
            self.son = time.monotonic()

    def bekle(self):
        """Pencere kapanınca döner. Çalışan tur varsa bitmesini bekler; bu sırada pencere yeniden açılabilir."""
        while not self.cikis.wait(0.5):
            if self.mobil:
                self.mobil_islem("mobil_durum")
            arkada_kal = self.tepsi_denetle()
            self.arkada_bildir()
            if arkada_kal:
                self.son = time.monotonic()
                continue
            gecen = time.monotonic() - self.son
            if not self.pencere and gecen > KAPANMA and (not self.merkez.mesgul() or gecen > EN_COK_BEKLEME):
                return

    def arkada_bildir(self):
        """Pencere kapandığı hâlde çalışma sürüyorsa bunu simgeden bildirir. Aynı metin bir kez gösterilir."""
        if self.pencere:
            self.pencere_vardi, self.kapandi = True, None
            return
        if not self.pencere_vardi:
            return
        if self.kapandi is None:
            self.kapandi = time.monotonic()
        if not (self.tepsi and self.tepsi.etkin) or time.monotonic() - self.kapandi < BILDIRIM_BEKLEME:
            return
        self.pencere_vardi = False
        metin = ("Tamamen kapatmak için saatin yanındaki simgeye sağ tıklayıp Kapat’ı seç." if self.merkez.tepside
                 else "Süren iş bitince kendiliğinden kapanır. Pencereyi açmak için simgeye tıkla.")
        if metin not in self.bildirilen and self.tepsi.bildirim("Araçlar arkada çalışıyor", metin):
            self.bildirilen.add(metin)

    def kapat_iste(self):
        """Uygulamayı, açık pencere sekmelerini ve tüm arka plan işlemlerini kapatır."""
        if not self.cikis.is_set():
            self.cikis.set()
            self.merkez.yayinla(tur="kapat")

    def tepsi_denetle(self):
        """Simgeyi gösterir ve durumunu günceller. Yalnızca ayar açıkken True döner: pencere kapansa da sunucu çalışır.
        Ayar kapalıyken simge, penceresiz süren iş boyunca görünür; sunucu iş bitince yine kapanır."""
        suren = (not self.pencere and self.merkez.mesgul() and time.monotonic() - self.son > KAPANMA)
        if not self.merkez.tepside and not suren:
            if self.tepsi:
                self.tepsi.kapat()
                self.tepsi = None
            return False
        if not self.tepsi:
            self.tepsi = SistemTepsisi("Araçlar", lambda: self.ac(), self.kapat_iste)
            self.tepsi.baslat()
        bekleyen = sum(bool(c.bekleyen) for c in list(self.merkez.canlilar.values()))
        self.tepsi.durum_guncelle(f"{bekleyen} onay bekliyor" if bekleyen else "çalışıyor" if self.merkez.mesgul() else "hazır")
        return self.merkez.tepside and self.tepsi.etkin


class Istek(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, *_):
        pass

    def yanit(self, kod, govde=b"", tur="application/json", csp=None):
        self.send_response(kod)
        for ad, deger in {**BASLIKLAR, **({"Content-Security-Policy": csp} if csp else {})}.items():
            self.send_header(ad, deger)
        self.send_header("Content-Type", tur if tur.startswith("image/") else tur + "; charset=utf-8")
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
            yol = self.path.split("?", 1)[0]
            if yol in DOSYALAR:
                ad, tur = DOSYALAR[yol]
                dosya = WEB / ad
                if dosya.is_file():
                    govde = dosya.read_bytes()
                elif yol == "/favicon.ico":
                    govde = _SIMGE_ONBELLEK.setdefault(yol, ico_baytlari())
                elif yol.startswith("/araclar-") and yol.endswith(".png"):
                    boyut = int(yol[len("/araclar-"):-len(".png")])
                    govde = _SIMGE_ONBELLEK.setdefault(yol, png_baytlari(boyut, ornek=4 if boyut <= 64 else 2))
                else:
                    govde = None
                if govde is None:
                    self.yanit(404)
                else:
                    self.yanit(200, govde, tur)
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
            ad = istek.get("islem")
            if ad in ("mobil_ac", "mobil_kapat", "mobil_durum"):
                veri = self.server.mobil_islem(ad)
            else:
                veri = self.server.merkez.islem(ad, istek.get("veri", {}))
            kod, sonuc = 200, {"veri": veri}
        except Hata as hata:
            kod, sonuc = 409, {"hata": str(hata)}
        except Exception as hata:
            self.server.merkez.hata_kaydet(f"işlem {ad}", hata)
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
            son_nabiz = time.monotonic()
            while True:
                try:
                    olay = kuyruk.get(timeout=0.5)
                    satir = json.dumps(olay, ensure_ascii=False).encode("utf-8")
                    self.wfile.write(satir + b"\n")
                    self.wfile.flush()
                    son_nabiz = time.monotonic()
                    if olay.get("tur") == "kapat":
                        break
                except queue.Empty:
                    if self.server.cikis.is_set():
                        break
                    if time.monotonic() - son_nabiz >= 3:
                        self.wfile.write(b"\n")
                        self.wfile.flush()
                        son_nabiz = time.monotonic()
        except OSError:
            pass
        finally:
            self.server.merkez.ayril(kuyruk)
            self.server.pencere_say(-1)


class MobilSunucu(ThreadingHTTPServer):
    """Yalnızca Tailscale Serve için ayrı bir yerel dinleyici."""
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def __init__(self, merkez):
        program, ad = tailscale_bul()
        self.kaynak = f"https://{ad}:8443"
        self.merkez = merkez
        self.eslesme = Eslesme()
        super().__init__(("127.0.0.1", 0), MobilIstek)
        try:
            self.surec = serve_baslat(program, self.server_port)
            threading.Thread(target=self.serve_forever, daemon=True).start()
        except Exception:
            self.server_close()
            raise

    def etkin(self):
        return (self.surec.poll() is None and self.eslesme.son > time.monotonic()
                and (self.eslesme.deneme > 0 or self.eslesme.oturum is not None))

    def kapat(self):
        self.eslesme.kapat()
        self.shutdown()
        self.server_close()
        surec_bitir(self.surec)


class MobilIstek(Istek):
    """Masaüstü API ve olay akışına yönlendirme yapmaz."""
    def do_GET(self):
        dosyalar = {"/": ("mobil.html", "text/html"), "/mobil.js": ("mobil.js", "text/javascript"),
                    "/pencere.css": DOSYALAR["/pencere.css"]}
        if self.path not in dosyalar:
            return self.yanit(404)
        ad, tur = dosyalar[self.path]
        self.yanit(200, (WEB / ad).read_bytes(), tur)

    def do_POST(self):
        self.close_connection = True
        if (self.headers.get("Origin") != self.server.kaynak or not self.server.etkin()
                or self.server.merkez.kasa.kilitli or self.headers.get_content_type() != "application/json"):
            return self.json(403, {"hata": "Mobil erişim kapalı."})
        oturum = self.server.eslesme
        if self.path != "/esles" and not oturum.gecerli(self.headers.get("X-Oturum", "")):
            return self.json(403, {"hata": "Tekrar eşleştir."})
        try:
            boy = int(self.headers.get("Content-Length", "0"))
            if not 0 < boy <= 65536:
                raise ValueError
            veri = json.loads(self.rfile.read(boy))
            if not isinstance(veri, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self.json(400, {"hata": "Geçersiz istek."})
        if self.path == "/esles":
            anahtar = oturum.ac(veri.get("kod"))
            if not anahtar:
                return self.json(403, {"hata": "Kod hatalı veya süresi dolmuş."})
            return self.json(200, {"oturum": anahtar})
        if not oturum.gecerli(self.headers.get("X-Oturum", "")):
            return self.json(403, {"hata": "Oturum kapandı."})
        if self.path == "/ayril":
            oturum.kapat()
            return self.json(200, {})
        try:
            sonuc = telefon_islemi(self.server.merkez, self.path[1:], veri)
        except Hata as hata:
            return self.json(409, {"hata": str(hata)})
        except Exception as hata:  # noqa: BLE001 - telefon yanıtsız kalmasın
            self.server.merkez.hata_kaydet(f"telefon {self.path}", hata)
            return self.json(500, {"hata": "Beklenmeyen hata. Bilgisayardaki pencereden dene."})
        self.json(200, sonuc)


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
            subprocess.Popen(komut, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            pencere_simgesini_netlestir()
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
    secim = p.add_mutually_exclusive_group()
    secim.add_argument("--no", type=int, help="Numarası verilen sohbeti aç")
    secim.add_argument("--canli", action="store_true", help="Canlı işler ekranını aç")
    a = p.parse_args(args)
    if a.no is not None and not 0 < a.no <= 2**53 - 1:
        p.error("Geçerli bir sohbet numarası gir.")
    hedef = f"~{a.no}" if a.no else "~canli" if a.canli else ""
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
                        print(url + hedef) if a.adres else pencere_ac(url + hedef, klasor)
                        return 0
                    if time.monotonic() >= son:
                        break
                    time.sleep(0.1)
                print("Sohbet zaten çalışıyor. Birkaç saniye sonra tekrar dene.", file=sys.stderr)
                return 1
            # Önceki sürümler kilit kullanmadan çalışıyor olabilir.
            url = acik_pencere(kayit)
            if url:
                print(url + hedef) if a.adres else pencere_ac(url + hedef, klasor)
                return 0
            return calistir(klasor, kayit, a.adres, guvenli=a.guvenli, hedef=hedef)
    except (RuntimeError, OSError, sqlite3.Error, ValueError) as hata:
        print(f"Sohbet açılamadı. {hata}", file=sys.stderr)
        return 1


def calistir(klasor, kayit, adres, guvenli=False, hedef=""):
    merkez = Merkez(klasor, guvenli=guvenli)
    servisler = ServisYoneticisi()
    merkez.servisler = servisler
    sunucu = Sunucu(merkez)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    servisler.baslat_arkaplanda(guvenli=guvenli, tarayici_acik=bool(merkez.ayar_oku().get("tarayici")),
                                bildir=lambda liste: merkez.yayinla(tur="servis", servisler=liste))
    merkez.kota_yoklamasini_baslat()
    if gun := merkez.ayar_oku()["saklama_gun"]:
        merkez.eski_sohbetleri_temizle(gun)
    kayit_yaz(kayit, {"port": sunucu.server_port, "anahtar": sunucu.anahtar})
    url = f"http://{sunucu.adres}/#{sunucu.anahtar}"
    sunucu.ac = lambda: pencere_ac(url, klasor)
    try:
        if adres or not pencere_ac(url + hedef, klasor):
            print(f"Sohbet bu adreste açık: {url}{hedef}", flush=True)
        else:
            print("Sohbet penceresi açıldı. Pencereyi kapatınca bu komut da biter.", flush=True)
        sunucu.son = time.monotonic() + 20  # tarayıcının açılmasına süre tanı
        sunucu.bekle()
    except KeyboardInterrupt:
        pass
    finally:
        kayit.unlink(missing_ok=True)
        sunucu.kapat_iste()
        time.sleep(0.15)  # açık pencerelere kapatma olayının ulaşması için
        if sunucu.tepsi:
            sunucu.tepsi.kapat()
        sunucu.shutdown()
        sunucu.server_close()
        merkez.kapat()
    return 0
