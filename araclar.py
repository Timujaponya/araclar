"""Araçlar ana menüsü."""
import os
import subprocess
import sys
from pathlib import Path

SURUM = "1.0.0"
KOK = Path(__file__).resolve().parent
SECENEKLER = {
    "1": ("Pano", "Projeler, dallar ve Git", "pano"),
    "2": ("Skills", "Kütüphane, presetler ve kurulum", "skills"),
    "3": ("Bakım ve temizlik", "Sistem, projeler ve önbellekler", "bakim"),
    "4": ("Devir", "Asistan kartları ve mesajlar", "devir"),
    "5": ("Rehber", "Kullanım kılavuzu", "rehber"),
}


def ac(ad):
    if ad in ("pano", "bakim"):
        hedef = [str(KOK / ad)]
    elif ad == "rehber":
        hedef = [str(KOK / "pano"), "rehber"]
    else:
        hedef = [str(KOK / "araclar.py"), "--sekme", ad]
    return subprocess.call([sys.executable, *hedef])


def bolum(ad):
    if ad == "rehber":
        from ortak_menu import Rehber
        return Rehber()
    if ad == "bakim":
        from bakim import merkez
        return merkez.arayuz_modulu().BakimApp()
    if str(KOK / "pano") not in sys.path:
        sys.path.insert(0, str(KOK / "pano"))
    from arayuz import PanoUygulamasi

    class Bolum(PanoUygulamasi):
        def on_mount(self):
            super().on_mount()
            self.call_after_refresh(self.action_sekme, "sekme-" + ad)

    return PanoUygulamasi() if ad == "pano" else Bolum()


def uygulama():
    from ortak_menu import AnaMenu
    son = 1
    proje = None
    while True:
        menu = AnaMenu(SECENEKLER, son)
        secim = menu.run()
        if not secim:
            return 0
        while secim:
            son = secim
            ekran = bolum(SECENEKLER[str(son)][2])
            ekran.araclar = {k: SECENEKLER[k] for k in menu.tuslar}
            ekran.bolum_no = son
            if hasattr(ekran, "secili_wt"):
                ekran.secili = proje
            secim = ekran.run()
            if hasattr(ekran, "secili_wt"):
                proje = ekran.secili


def konsolsuz():
    """Gizli konsollu bir süreçte çalıştırır; git, asistan ve torun süreçleri yeni CMD açıp göz kırpmaz."""
    import ctypes
    from baglanti import gizli_konsol_baslat
    r = subprocess.run([str(Path(sys.executable).with_name("python.exe")), str(Path(__file__).resolve()), *sys.argv[1:]],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                       env={**os.environ, "PYTHONUTF8": "1"}, **gizli_konsol_baslat())
    if r.returncode:
        ctypes.windll.user32.MessageBoxW(None, r.stderr.decode("utf-8", "replace")[-1000:] or "Araçlar açılamadı.", "Araçlar", 0x10)
    return r.returncode


def doktor():
    """Kurulumu yerel olarak denetler, hiçbir asistana mesaj göndermez."""
    import shutil
    from asistanlar import ADAPTORLER

    print(f"Python {sys.version.split()[0]} · {sys.executable}")
    hatalar = []
    komutlar = [("Git", "git")] + [(s.BASLIK, s.KOMUT) for s in ADAPTORLER.values()
                                     if not s.DENEYSEL or shutil.which(s.KOMUT)]
    if os.name == "nt":
        komutlar.append(("WSL", "wsl.exe"))
    elif os.environ.get("WSL_DISTRO_NAME"):
        print("WSL · " + os.environ["WSL_DISTRO_NAME"])
    for ad, komut in komutlar:
        yol = shutil.which(komut)
        if not yol:
            print(f"{ad} · {komut} PATH içinde bulunamadı.")
            hatalar.append(ad)
            continue
        try:
            from baglanti import gizli_surec_secenekleri
            r = subprocess.run([yol, "--status" if ad == "WSL" else "--version"],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=8,
                               **gizli_surec_secenekleri(alt_surec=True))
            metin = (r.stdout or r.stderr).decode("utf-16-le" if ad == "WSL" and b"\0" in r.stdout else "utf-8", "replace")
            if r.returncode or not metin.strip():
                raise ValueError()
            print(f"{ad} · {metin.strip().splitlines()[0]} · {yol}")
        except (OSError, subprocess.TimeoutExpired, ValueError):
            hatalar.append(ad)
            print(f"{ad} · Denetim başarısız. Kurulumu kontrol et. {yol}")
    return int(bool(hatalar))


def baslat(args=None):
    """Komut satırından iş kartı açar (C99). Asistan çalıştırmaz; iş sohbet penceresinde devralınır."""
    import argparse
    p = argparse.ArgumentParser(prog="araclar baslat", description="Sohbet penceresinde devralınacak bir iş kartı açar.")
    p.add_argument("gorev", help="İş açıklaması")
    p.add_argument("--ajan", default="antigravity", help="Asistan adı")
    p.add_argument("--proje", default=".", help="Proje klasörü")
    a = p.parse_args(args)
    kok = Path(a.proje).resolve()
    import uuid
    from devir import devir as devir_araci
    try:
        # Ayrı ad: asistanın o anda üzerinde çalıştığı kart ezilmesin.
        ad = devir_araci.ad_dogrula(f"{a.ajan}-is{uuid.uuid4().hex[:6]}")
        kart = {"gorev": a.gorev, "sonraki": a.gorev, "alan": [], **devir_araci.git_bilgisi(kok),
                "durum": "beklemede", "devredilen": a.ajan, "zaman": devir_araci.simdi()}
        devir_araci.kart_yaz(devir_araci.kayit_klasoru(kok), ad, kart)
    except (devir_araci.Hata, OSError) as hata:
        print(f"İş kartı açılamadı: {hata}", file=sys.stderr)
        return 1
    print(f"İş kartı açıldı ({ad}). Sohbet penceresinin ilk ekranından devral.")
    return 0


def pano_main():
    yol = str(KOK / "pano")
    if yol not in sys.path:
        sys.path.insert(0, yol)
    import komutlar
    return komutlar.main()


def bakim_main():
    yol = str(KOK / "bakim")
    if yol not in sys.path:
        sys.path.insert(0, yol)
    import merkez
    return merkez.main()


def main():
    if sys.argv[1:2] in (["--surum"], ["--version"]):
        print(f"araclar {SURUM}")
        return 0
    if sys.stdout is None:  # Başlat menüsü kısayolu pythonw ile açar
        return konsolsuz()
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] in (["durum"], ["kullanim"]):
        from pencere import raporlar
        return raporlar.main(sys.argv[1], sys.argv[2:])
    if sys.argv[1:2] == ["doktor"]:
        return doktor()
    if sys.argv[1:2] == ["baslat"]:
        return baslat(sys.argv[2:])
    if sys.argv[1:2] == ["sohbet"]:
        from pencere import sunucu
        return sunucu.main(sys.argv[2:])
    if sys.argv[1:2] == ["baglanti"]:
        import baglanti
        return baglanti.main(sys.argv[2:])
    if len(sys.argv) == 3 and sys.argv[1] == "--sekme":
        bolum(sys.argv[2]).run()
        return 0
    if sys.stdin.isatty() and sys.stdout.isatty() and len(sys.argv) == 1:
        try:
            import textual
        except ModuleNotFoundError as hata:
            if hata.name != "textual":
                raise
        else:
            return uygulama()
    while True:
        print("\n  ARAÇLAR    /    Ana menü\n")
        for tus, (baslik, bilgi, _) in SECENEKLER.items():
            print(f"  {tus}   {baslik:21} {bilgi}")
        print("\n  q   Çıkış")
        if "--help" in sys.argv:
            print("  araclar --metin   Basit menü")
            print("  araclar sohbet    Sohbet penceresi (--no N veya --canli)")
            print("  araclar durum      Canlı işler, onaylar ve kota devirleri (--izle --onay --ajan --proje)")
            print("  araclar kullanim   İstek, token ve ücret özeti (--gun 7 --json)")
            print("  araclar doktor    Yerel kurulum denetimi")
            print("  araclar baglanti   Asistan durumları ve canlı sohbet denemesi")
            return 0
        try:
            tus = input("\n  Seçim > ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            return 0
        if tus in ("q", "0"):
            return 0
        if tus in SECENEKLER:
            ac(SECENEKLER[tus][2])
        else:
            print("  1–5 arasında bir sayı veya q gir.")


if __name__ == "__main__":
    sys.exit(main())
