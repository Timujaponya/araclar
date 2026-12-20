"""Telefondan kontrol: pencere açıkken ev ağından ya da Tailscale'den bağlanan kısıtlı bir sayfa. Yalnızca standart kütüphane.

Pencerenin kendi sunucusu yine yalnızca 127.0.0.1'i dinler. Telefon için ayrı bir dinleyici, kullanıcının seçtiği tek bir
adreste (ör. 192.168.1.20 ya da Tailscale'in 100.x adresi) açılır ve yalnızca aşağıdaki birkaç işlemi kabul eder:
sohbetleri görmek, onay vermek, durdurmak, mesaj göndermek ve otomatik onayı açıp kapatmak.

Telefon bilgisayarda gösterilen 6 haneli kodla bir kez eşleşir; karşılığında uzun bir anahtar alır ve onu saklar.
Bilgisayarda yalnızca anahtarın özeti tutulur. Kod 3 dakika geçerlidir ve 5 yanlış denemede iptal olur.
"""
import hashlib
import ipaddress
import json
import os
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .sohbet_ek import Hata

WEB = Path(__file__).resolve().parent / "web"
DOSYALAR = {"/": ("telefon.html", "text/html"), "/telefon.css": ("telefon.css", "text/css"),
            "/telefon.js": ("telefon.js", "text/javascript")}
BASLIKLAR = {"Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
                                        "img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
             "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
VARSAYILAN_PORT = 47821
KOD_SURESI = 180
KOD_DENEME = 5
EN_COK_CIHAZ = 5
EN_BUYUK_ISTEK = 64_000
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")
# Telefonun çağırabildiği işlemler; gerisi (dosya silme, ayarlar, kurulum ...) yalnızca bilgisayardaki pencerede.
ISLEMLER = ("ozet", "sohbet", "yanitla", "durdur", "gonder", "yeni", "oto_onay")


def adresler():
    """Telefonun ulaşabileceği bu bilgisayar adresleri; Tailscale önce."""
    bulunan = set()
    try:
        bulunan.update(a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET))
    except OSError:
        pass
    try:  # varsayılan ağ kartının adresi; paket gönderilmez
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            bulunan.add(s.getsockname()[0])
    except OSError:
        pass
    sonuc = []
    for ip in bulunan:
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if a in TAILSCALE:
            sonuc.append({"ip": ip, "tur": "tailscale", "ad": f"Tailscale · {ip}"})
        elif a.is_private and not a.is_loopback and not a.is_link_local:
            sonuc.append({"ip": ip, "tur": "yerel", "ad": f"Ev ağı · {ip}"})
    return sorted(sonuc, key=lambda x: (x["tur"] != "tailscale", x["ip"]))


def ozet_al(anahtar):
    return hashlib.sha256(anahtar.encode()).hexdigest()


class Telefon:
    """Telefon dinleyicisinin durumu. Merkez bir tane tutar; pencere `telefon_*` işlemleriyle yönetir."""

    def __init__(self, merkez):
        self.merkez, self.sunucu, self.kod = merkez, None, None  # kod: (metin, son, kalan deneme)
        self.kilit = threading.Lock()

    def _ayar(self):
        return dict(self.merkez.ayar_oku()["telefon"])

    def _ayar_yaz(self, **alanlar):
        self.merkez._ayar("telefon", {**self._ayar(), **alanlar})

    # --- pencereden ---
    def durum(self):
        a = self._ayar()
        with self.kilit:
            kod = self.kod if self.kod and self.kod[1] > time.time() and self.kod[2] > 0 else None
        return {"acik": bool(self.sunucu), "adres": self.adres(), "ip": a["ip"], "adresler": adresler(),
                "kod": kod[0] if kod else None, "kod_kalan": int(kod[1] - time.time()) if kod else 0,
                "cihazlar": [{"ad": c["ad"], "zaman": c["zaman"]} for c in a["cihazlar"]]}

    def adres(self):
        return f"http://{self.sunucu.adres}/" if self.sunucu else None

    def ac(self, ip=None):
        secenekler = adresler()
        ip = ip or self._ayar()["ip"] or (secenekler[0]["ip"] if secenekler else "")
        if ip not in {s["ip"] for s in secenekler}:
            raise Hata("Bu bilgisayarda telefonun ulaşabileceği bir ağ adresi bulunamadı. Wi-Fi'ye ya da Tailscale'e bağlan.")
        self.kapat(kalici=False)
        port = self._ayar()["port"] or VARSAYILAN_PORT
        try:
            sunucu = TelefonSunucusu(self, ip, port)
        except OSError:
            try:
                sunucu = TelefonSunucusu(self, ip, 0)
            except OSError as hata:
                raise Hata(f"Telefon bağlantısı açılamadı: {hata}") from hata
        threading.Thread(target=sunucu.serve_forever, daemon=True).start()
        self.sunucu = sunucu
        self._ayar_yaz(acik=True, ip=ip, port=sunucu.server_port)
        if not self._ayar()["cihazlar"]:
            self.yeni_kod()
        return self.durum()

    def kapat(self, kalici=True):
        sunucu, self.sunucu = self.sunucu, None
        if sunucu:
            sunucu.shutdown()
            sunucu.server_close()
        if kalici:
            self._ayar_yaz(acik=False)
            with self.kilit:
                self.kod = None
        return self.durum()

    def acilista(self):
        """Önceki açılışta açık bırakıldıysa yeniden açar; adres artık yoksa sessizce kapalı kalır."""
        if self._ayar()["acik"]:
            try:
                self.ac()
            except Hata:
                pass

    def yeni_kod(self):
        with self.kilit:
            self.kod = (f"{secrets.randbelow(10 ** 6):06d}", time.time() + KOD_SURESI, KOD_DENEME)
        return self.durum()

    def unut(self):
        self._ayar_yaz(cihazlar=[])
        return self.durum()

    # --- telefondan ---
    def eslestir(self, kod, ad="Telefon"):
        with self.kilit:
            if not self.kod or self.kod[1] < time.time() or self.kod[2] <= 0:
                raise Hata("Kodun süresi doldu. Bilgisayarda Ayarlar > Telefondan kontrol'de yeni kod al.")
            if not secrets.compare_digest(str(kod).strip().encode(), self.kod[0].encode()):
                self.kod = (self.kod[0], self.kod[1], self.kod[2] - 1)
                raise Hata("Kod yanlış." + ("" if self.kod[2] else " Çok deneme oldu; bilgisayarda yeni kod al."))
            self.kod = None
        anahtar = secrets.token_urlsafe(32)
        cihazlar = self._ayar()["cihazlar"][-(EN_COK_CIHAZ - 1):]
        ad = (str(ad).strip() or "Telefon")[:40]
        self._ayar_yaz(cihazlar=[*cihazlar, {"ad": ad, "ozet": ozet_al(anahtar), "zaman": time.time()}])
        self.merkez.yayinla(tur="telefon")
        return anahtar

    def dogrula(self, anahtar):
        if not anahtar:
            return False
        ozet = ozet_al(anahtar).encode()
        return any(secrets.compare_digest(ozet, c["ozet"].encode()) for c in self._ayar()["cihazlar"])

    def islem(self, ad, veri):
        m = self.merkez
        if ad not in ISLEMLER:
            raise Hata("Bu işlem telefondan yapılamaz.")
        if m.kasa.kilitli:
            raise Hata("Sohbetler kilitli. Bilgisayardaki pencerede parolanı yaz.")
        if ad == "ozet":
            return self.ozet()
        if ad == "sohbet":
            return m.islem("sohbet", {"no": int(veri["no"])})
        if ad == "yanitla":
            return m.islem("yanitla", {"no": int(veri["no"]), "izin": str(veri["izin"]), "kabul": veri.get("kabul") is True})
        if ad == "durdur":
            return m.islem("durdur", {"no": int(veri["no"])})
        if ad == "gonder":
            return self._sor_yok(m.islem("gonder", {"mesaj": str(veri.get("mesaj", "")), "no": int(veri["no"])}))
        if ad == "yeni":
            return self.yeni_sohbet(str(veri.get("yol", "")), str(veri.get("mesaj", "")))
        return m.islem("ayar_yaz", {"oto_onay": veri.get("acik") is True}) and self.ozet()

    @staticmethod
    def _sor_yok(sonuc):
        if "sor" in sonuc:  # klasör, kota ya da sır uyarısı: seçimler pencerede
            raise Hata("Bu mesaj için bir seçim gerekiyor. Bilgisayardaki pencereden gönder.")
        return sonuc

    def yeni_sohbet(self, yol, mesaj):
        """Telefondan yeni sohbet: projenin son sohbetindeki asistanla, varsayılan modda."""
        r = self.merkez.db.execute("SELECT ajan FROM sohbet WHERE yol=? AND ajan IS NOT NULL ORDER BY COALESCE(zaman,0) DESC LIMIT 1",
                                   (yol,)).fetchone()
        if not r:
            raise Hata("Bu projede önce bilgisayardan bir sohbet başlat.")
        return self._sor_yok(self.merkez.islem("gonder", {"mesaj": mesaj, "yol": yol, "ajan": r["ajan"]}))

    def ozet(self):
        """Telefonun ana ekranı: sohbetler, bekleyen onaylar ve otomatik onay."""
        m = self.merkez
        liste = m.liste()["sohbetler"]
        basliklar = {s["no"]: s["baslik"] for s in liste}
        bekleyen = []
        with m.kilit:
            for no, c in m.canlilar.items():
                if c.bekleyen:
                    oge = next((o for o in c.ogeler if o.get("no") == c.bekleyen[0]), None)
                    if oge:
                        bekleyen.append({"sohbet": no, "sohbet_baslik": basliklar.get(no, ""), "oge": json.loads(json.dumps(oge))})
        projeler = list(dict.fromkeys(s["yol"] for s in liste if s["yol"]))
        return {"oto_onay": m.ayar_oku()["oto_onay"], "bekleyen": bekleyen, "projeler": projeler[:20],
                "sohbetler": [{k: s.get(k) for k in ("no", "baslik", "yol", "hal", "ajan", "zaman")} for s in liste[:30]]}


class TelefonSunucusu(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # Windows'ta aynı portu başka sürecin de almasına izin verirdi

    def __init__(self, telefon, ip, port):
        self.telefon = telefon
        super().__init__((ip, port), TelefonIstek)
        self.adres = f"{ip}:{self.server_port}"

    def handle_error(self, request, client_address):
        pass  # telefon ağdan düştü; pencereyi etkilemez


class TelefonIstek(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30

    def log_message(self, *_):
        pass

    def yanit(self, kod, govde=b"", tur="application/json"):
        self.send_response(kod)
        for ad, deger in BASLIKLAR.items():
            self.send_header(ad, deger)
        self.send_header("Content-Type", tur + "; charset=utf-8")
        self.send_header("Content-Length", str(len(govde)))
        self.end_headers()
        self.wfile.write(govde)

    def json(self, kod, veri):
        self.yanit(kod, json.dumps(veri, ensure_ascii=False).encode("utf-8"))

    def izinli(self):
        """Adı bu adrese çözülen yabancı siteler (DNS rebinding) ve başka sitelerden gelen istekler durur."""
        adres = self.server.adres
        tamam = self.headers.get("Host") == adres and self.headers.get("Origin") in (None, f"http://{adres}")
        if not tamam:
            self.close_connection = True
            self.json(403, {"hata": "İzin yok."})
        return tamam

    def do_GET(self):
        if not self.izinli():
            return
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
            if not isinstance(istek, dict) or not isinstance(istek.get("veri", {}), dict):
                raise ValueError
        except ValueError:
            self.close_connection = True
            return self.json(400, {"hata": "İstek anlaşılamadı."})
        t = self.server.telefon
        try:
            if self.path == "/eslestir":
                return self.json(200, {"anahtar": t.eslestir(istek.get("kod", ""), istek.get("ad", "Telefon"))})
            if self.path != "/islem":
                return self.json(404, {"hata": "Bulunamadı."})
            if not t.dogrula(self.headers.get("X-Telefon", "")):
                return self.json(401, {"hata": "Bu telefon eşleşmemiş ya da bağlantısı kaldırılmış."})
            self.json(200, {"veri": t.islem(istek.get("islem"), istek.get("veri", {}))})
        except Hata as hata:
            if self.path == "/eslestir":
                time.sleep(1)  # kod tahminini yavaşlatır
            self.json(409, {"hata": str(hata)})
        except (KeyError, TypeError, ValueError):
            self.json(400, {"hata": "İstek anlaşılamadı."})
        except Exception as hata:
            self.json(500, {"hata": f"Beklenmeyen hata: {hata}"})
