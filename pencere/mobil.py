"""Telefona ayrılan, süreli ve tek kullanımlık sohbet erişimi."""
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .merkez import Hata


class Eslesme:
    def __init__(self):
        self.kilit = threading.Lock()
        self.kod = f"{secrets.randbelow(100_000_000):08d}"
        self.deneme = 5
        self.son = time.monotonic() + 300
        self.oturum = None

    def ac(self, kod):
        with self.kilit:
            if not self.kod or time.monotonic() >= self.son or not self.deneme:
                return None
            self.deneme -= 1
            if not isinstance(kod, str) or not secrets.compare_digest(self.kod.encode(), kod.encode()):
                return None
            self.kod = None
            self.oturum = secrets.token_urlsafe(32)
            self.son = time.monotonic() + 8 * 3600
            return self.oturum

    def gecerli(self, anahtar):
        with self.kilit:
            return bool(self.oturum and time.monotonic() < self.son
                        and secrets.compare_digest(self.oturum.encode(), anahtar.encode()))

    def kapat(self):
        with self.kilit:
            self.kod = self.oturum = None
            self.son = 0


def tailscale_bul():
    program = shutil.which("tailscale")
    if not program and os.name == "nt":
        yol = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Tailscale/tailscale.exe"
        if yol.is_file():
            program = str(yol)
    if not program:
        raise Hata("Bilgisayara ve telefona Tailscale kurup aynı özel ağa bağlan.")
    try:
        sonuc = subprocess.run([program, "status", "--json"], capture_output=True, timeout=6,
                               check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        bilgi = json.loads(sonuc.stdout)
        ad = bilgi["Self"]["DNSName"].rstrip(".").lower()
        if bilgi["BackendState"] != "Running" or not re.fullmatch(r"[a-z0-9.-]+\.ts\.net", ad):
            raise ValueError
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError) as hata:
        raise Hata("Tailscale bağlantısını ve MagicDNS ayarını kontrol et.") from hata
    return program, ad


def telefon_islemi(merkez, ad, veri):
    """Telefonun yapabildiği işlemler ve sunucuya iletilecek alanlar sınırlıdır."""
    if ad == "liste":
        return [{"no": s["no"], "baslik": s["baslik"], "hal": s["hal"],
                 "ajan": s.get("calisan") or s["ajan"], "proje": Path(s["yol"]).name}
                for s in merkez.islem("liste", {})["sohbetler"]]
    if ad == "secenekler":
        bilgi = merkez.islem("acilis", {})
        return {"projeler": bilgi["projeler"],
                "asistanlar": [{"ad": a["ad"], "baslik": a["baslik"]} for a in bilgi["asistanlar"]
                               if a["kurulu"] and "sor" in a["modlar"] and (not a.get("yerel") or bilgi["ayar"]["yerel_gorev"])]}
    no = veri.get("no")
    if not (ad == "gonder" and no is None) and (type(no) is not int or no <= 0):
        raise Hata("Sohbet seç.")
    if ad == "gonder":
        mesaj, kimlik = veri.get("mesaj"), veri.get("istek")
        if not isinstance(mesaj, str) or not isinstance(kimlik, str) or not re.fullmatch("[a-f0-9-]{36}", kimlik):
            raise Hata("Mesaj veya istek numarası eksik.")
        girdi = {"mesaj": mesaj, "mod": "sor", "istek": f"mobil-{no}-{kimlik}"}
        if no is None:
            secim = telefon_islemi(merkez, "secenekler", {})
            if (veri.get("yol") not in [p["yol"] for p in secim["projeler"]]
                    or veri.get("ajan") not in [a["ad"] for a in secim["asistanlar"]]):
                raise Hata("Kayıtlı proje ve kurulu asistan seç.")
            return merkez.islem(ad, dict(girdi, yol=veri["yol"], ajan=veri["ajan"]))

        return merkez.islem(ad, dict(girdi, no=no))
    if ad == "sohbet":
        if veri.get("olayNo") == merkez.olay_no:
            return {"ayni": True}
        s = merkez.islem(ad, {"no": no})
        return {k: s[k] for k in ("no", "baslik", "ajan", "mod", "turlar", "olayNo")}
    if ad == "durdur":
        return merkez.islem(ad, {"no": no})
    if ad == "yanitla" and isinstance(veri.get("izin"), str) and type(veri.get("kabul")) is bool:
        return merkez.islem(ad, {"no": no, "izin": veri["izin"], "kabul": veri["kabul"]})
    raise Hata("Bu işlem telefonda kullanılamıyor.")
