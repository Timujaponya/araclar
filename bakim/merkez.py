"""
bakim: bu bilgisayardaki bakım ve temizlik araçlarını tek yerde toplayan merkez.

Her araç bir eklentidir: `eklentiler/` altındaki (ya da kullanıcının eklenti klasöründeki) bir .py dosyası,
içinde `ARAC = Arac(...)` tanımlar. Yeni araç eklemek için dosya bırakmak yeter (`bakim yeni AD` şablon yazar);
çıkarmak için dosyayı silmek ya da `bakim kapat AD` demek yeter.

  bakim                         arayüz (Textual yoksa ya da --metin ile numaralı menü)
  bakim liste                   araçlar ve eylemleri
  bakim durum                   açık araçların hepsinin durum raporu
  bakim temizle [--evet]        açık araçların hepsinin temizliği (her biri ayrı onay ister)
  bakim ARAÇ                    aracın menüsü
  bakim ARAÇ EYLEM [--evet] [..]   tek eylem (ör. bakim pano temizle, bakim sistem path)
  bakim EYLEM                   eylem tek araçta varsa onu, birkaç araçta varsa hepsini çalıştırır
  bakim kapat|ac ARAÇ           aracı menüden çıkar / geri al (dosyaya dokunmaz)
  bakim yeni AD                 kullanıcı eklenti klasörüne şablon araç yaz
  bakim ayar                    ayar dosyası ve eklenti klasörleri

Yalnızca Python standart kütüphanesi kullanır.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

BURASI = Path(__file__).resolve().parent
KOK = BURASI.parent  # depoda ve kurulumda aynı düzen: <kök>/{bakim,pano,devir}
WINDOWS = os.name == "nt"
YERLESIK = ("liste", "kapat", "ac", "yeni", "ayar", "yardim")
PENCERE_ISARETI = "@@bakim-soru@@ "  # sohbet penceresinin aradığı satır başı


class Hata(Exception):
    pass


# --- eklenti arayüzü -----------------------------------------------------------

@dataclass
class Baglam:
    """Eylemlere verilen bağlam: onay, seçim, ek argümanlar."""
    evet: bool = False
    args: list[str] = field(default_factory=list)
    etkilesimli: bool | None = None

    def __post_init__(self):
        if self.etkilesimli is None:
            self.etkilesimli = sys.stdin is not None and sys.stdin.isatty()
        # Sohbet penceresi eylemi alt süreçte çalıştırır: sorular işaretli satırla bildirilir, verilen
        # yanıtlar BAKIM_YANIT'tan soru metniyle eşlenir. Yanıtı olmayan soru "hayır / hiçbiri" sayılır.
        self.pencere = os.environ.get("BAKIM_PENCERE") == "1"
        try:
            self._yanitlar = list(json.loads(os.environ.get("BAKIM_YANIT") or "[]")) if self.pencere else []
        except (ValueError, TypeError):
            self._yanitlar = []

    def _pencere_sor(self, veri: dict):
        """Pencere kipinde soruyu bildirir ve aynı metinli sorunun yanıtını (yoksa None) döndürür. Yanıtlar
        sırayla değil soru metniyle eşlenir: yeniden çalıştırmada bir soru çıkmazsa ötekiler kaymaz."""
        i = next((i for i, y in enumerate(self._yanitlar) if isinstance(y, dict) and y.get("soru") == veri["soru"]), None)
        yanit = self._yanitlar.pop(i).get("yanit") if i is not None else None
        print(PENCERE_ISARETI + json.dumps({**veri, "yanitlandi": i is not None}, ensure_ascii=False), flush=True)
        return yanit

    def baslik(self, metin: str) -> None:
        print(f"\n== {metin} ==")

    def sor(self, soru: str) -> str:
        if not self.etkilesimli:
            return ""
        try:
            return input(soru).strip()
        except EOFError:
            return ""

    def onay(self, soru: str) -> bool:
        if self.evet:
            return True
        if self.pencere:
            return self._pencere_sor({"tur": "onay", "soru": soru}) is True
        if not self.etkilesimli:
            print(f"{soru} → atlandı (etkileşimsiz çalıştırmada --evet ver)")
            return False
        return self.sor(f"{soru} [e/H] ").lower() in ("e", "evet", "y", "yes")

    def sec(self, ogeler: list[str], soru: str = "Hangileri?") -> list[int]:
        """Numaralı listeden seçim. --evet: hepsi. Boş cevap: hiçbiri."""
        if not ogeler:
            return []
        if self.pencere and not self.evet:
            yanit = self._pencere_sor({"tur": "sec", "soru": soru, "ogeler": list(ogeler)})
            secilen = set(yanit) if isinstance(yanit, list) else set()
            return [i for i, o in enumerate(ogeler) if o in secilen]  # yeniden taramada sıra kayabilir: metinle eşle
        for i, o in enumerate(ogeler, 1):
            print(f"  {i:>2}) {o}")
        if self.evet:
            return list(range(len(ogeler)))
        if not self.etkilesimli:
            print("Uygulamak için --evet ver (hepsi) ya da menüden seçerek çalıştır.")
            return []
        cevap = self.sor(f"{soru} (numaralar, ör. 1 3 · h: hepsi · boş: vazgeç) ")
        return secimi_ayristir(cevap, len(ogeler))

    def secenek(self, ad: str, varsayilan: str | None = None) -> str | None:
        """Ek argümanlardan '--ad DEĞER' ya da '--ad=DEĞER'."""
        for i, a in enumerate(self.args):
            if a == f"--{ad}" and i + 1 < len(self.args):
                return self.args[i + 1]
            if a.startswith(f"--{ad}="):
                return a.split("=", 1)[1]
        return varsayilan


def secimi_ayristir(cevap: str, n: int) -> list[int]:
    cevap = cevap.strip().lower()
    if cevap in ("h", "hepsi", "a", "all", "*"):
        return list(range(n))
    secilen: list[int] = []
    for parca in cevap.replace(",", " ").split():
        if "-" in parca:
            bas, _, son = parca.partition("-")
            if bas.isdigit() and son.isdigit():
                secilen += [i - 1 for i in range(int(bas), int(son) + 1) if 1 <= i <= n]
        elif parca.isdigit() and 1 <= int(parca) <= n:
            secilen.append(int(parca) - 1)
    return sorted(set(secilen))


@dataclass
class Eylem:
    ad: str
    aciklama: str
    calistir: Callable[[Baglam], int | None]
    yazar: bool = True  # bir şeyi değiştirebilir mi (durum raporları False)
    yalniz_komut: bool = False  # arayüzden değil, yalnızca komut satırından (ör. kendi kurulumunu silen)
    pencerede: bool = True  # sohbet penceresinden çalıştırılabilir mi (uzun süren, yönetici isteyenler değil)


@dataclass
class Arac:
    ad: str
    baslik: str
    aciklama: str = ""
    eylemler: list[Eylem] = field(default_factory=list)
    uygunluk: Callable[[], str | None] | None = None  # kullanılamıyorsa nedeni
    sira: int = 50  # menüdeki yeri (küçük önce)
    kaynak: str = ""  # eklenti dosyası (merkez doldurur)

    def eylem(self, ad: str) -> Eylem | None:
        return next((e for e in self.eylemler if e.ad == ad), None)

    def engel(self) -> str | None:
        try:
            return self.uygunluk() if self.uygunluk else None
        except Exception as e:  # noqa: BLE001 - eklentinin hatası merkezi düşürmesin
            return f"denetlenemedi: {e}"


# --- ayar ----------------------------------------------------------------------

def ayar_klasoru() -> Path:
    if ortam := os.environ.get("BAKIM_AYAR"):
        return Path(ortam)
    return Path.home() / ".config" / "bakim"


def ayar_oku() -> dict:
    dosya = ayar_klasoru() / "ayar.json"
    try:
        veri = json.loads(dosya.read_text("utf-8"))
        return veri if isinstance(veri, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError) as e:
        raise Hata(f"ayar dosyası okunamadı: {dosya} ({e})") from e


def ayar_yaz(veri: dict) -> None:
    dosya = ayar_klasoru() / "ayar.json"
    dosya.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=dosya.parent, prefix=".yaz-")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(veri, ensure_ascii=False, indent=2) + "\n")
    os.replace(gecici, dosya)


def eklenti_klasorleri() -> list[Path]:
    klasorler = [BURASI / "eklentiler", ayar_klasoru() / "eklentiler"]
    for ek in ayar_oku().get("eklenti_klasorleri", []):
        klasorler.append(Path(os.path.expanduser(str(ek))))
    return klasorler


# --- keşif ---------------------------------------------------------------------

@dataclass
class Kesif:
    araclar: dict[str, Arac] = field(default_factory=dict)
    kapali: set[str] = field(default_factory=set)
    hatalar: list[str] = field(default_factory=list)

    def acik(self) -> list[Arac]:
        return [a for a in self.sirali() if a.ad not in self.kapali]

    def sirali(self) -> list[Arac]:
        return sorted(self.araclar.values(), key=lambda a: (a.sira, a.ad))


def _yukle(dosya: Path) -> Arac:
    ad = f"bakim_eklenti_{dosya.stem}_{abs(hash(str(dosya)))}"
    spec = importlib.util.spec_from_file_location(ad, dosya)
    if spec is None or spec.loader is None:
        raise Hata("yüklenemedi")
    modul = importlib.util.module_from_spec(spec)
    sys.modules[ad] = modul
    spec.loader.exec_module(modul)
    arac = getattr(modul, "ARAC", None)
    if not isinstance(arac, Arac):
        raise Hata("ARAC = Arac(...) tanımlı değil")
    arac.kaynak = str(dosya)
    return arac


def kesfet(klasorler: list[Path] | None = None) -> Kesif:
    """Klasörlerdeki eklentileri yükler. Aynı adlı araçta sonraki klasör kazanır (kullanıcı eklentisi
    yerleşiği ezer). '_' ile başlayan dosyalar atlanır."""
    if str(BURASI) not in sys.path:
        sys.path.insert(0, str(BURASI))  # eklentiler `from merkez import ...` diyebilsin
    k = Kesif()
    try:
        k.kapali = set(ayar_oku().get("kapali", []))
    except Hata as e:
        k.hatalar.append(str(e))
    for klasor in klasorler if klasorler is not None else eklenti_klasorleri():
        if not klasor.is_dir():
            continue
        for dosya in sorted(klasor.glob("*.py")):
            if dosya.name.startswith("_"):
                continue
            try:
                arac = _yukle(dosya)
            except Exception as e:  # noqa: BLE001 - bozuk eklenti ötekileri engellemesin
                k.hatalar.append(f"{dosya}: {e}")
                continue
            k.araclar[arac.ad] = arac
    return k


# --- çalıştırma ----------------------------------------------------------------

def eylem_calistir(arac: Arac, eylem: Eylem, b: Baglam) -> int:
    if engel := arac.engel():
        print(f"{arac.ad}: kullanılamıyor ({engel})")
        return 1
    try:
        sonuc = eylem.calistir(b)
    except KeyboardInterrupt:
        print("\nyarıda kesildi")
        return 130
    except Exception as e:  # noqa: BLE001
        print(f"{arac.ad} {eylem.ad}: hata: {e}", file=sys.stderr)
        return 1
    return int(sonuc or 0)


def hepsinde_calistir(k: Kesif, eylem_adi: str, b: Baglam) -> int:
    """Eylemi, onu tanımlayan bütün açık araçlarda sırayla çalıştırır."""
    kod = 0
    bulundu = False
    for arac in k.acik():
        e = arac.eylem(eylem_adi)
        if e is None:
            continue
        bulundu = True
        b.baslik(f"{arac.ad} · {arac.baslik}")
        if engel := arac.engel():
            print(f"atlandı: {engel}")
            continue
        kod = max(kod, eylem_calistir(arac, e, b))
    if not bulundu:
        print(f"'{eylem_adi}' eylemi olan açık araç yok.")
        return 1
    return kod


def liste_metni(k: Kesif) -> list[str]:
    satirlar = []
    for a in k.sirali():
        durum = "kapalı" if a.ad in k.kapali else (f"kullanılamaz: {e}" if (e := a.engel()) else "açık")
        satirlar.append(f"{a.ad:<10} {a.baslik}  [{durum}]")
        if a.aciklama:
            satirlar.append(f"{'':<10} {a.aciklama}")
        for e in a.eylemler:
            satirlar.append(f"{'':<10}   {e.ad:<12} {e.aciklama}")
    for h in k.hatalar:
        satirlar.append(f"! eklenti yüklenemedi: {h}")
    return satirlar


SABLON = '''"""{ad}: kendi bakım aracın. `bakim {ad}` ile çalışır; silmek için bu dosyayı sil."""
from merkez import Arac, Baglam, Eylem


def durum(b: Baglam) -> int:
    print("her şey yolunda")
    return 0


def temizle(b: Baglam) -> int:
    adaylar = ["örnek aday 1", "örnek aday 2"]
    for i in b.sec(adaylar, "Hangileri silinsin?"):
        print(f"silinecekti: {{adaylar[i]}}")
    return 0


ARAC = Arac(
    ad="{ad}",
    baslik="{ad}",
    aciklama="kısa açıklama",
    eylemler=[
        Eylem("durum", "durum raporu", durum, yazar=False),
        Eylem("temizle", "temizlik", temizle),
    ],
    sira=90,
)
'''


def yeni_eklenti(ad: str) -> Path:
    if not ad.replace("-", "_").isidentifier() or ad in YERLESIK:
        raise Hata(f"geçersiz araç adı: {ad!r} (harf, rakam, '_'; yerleşik komut adları olmaz)")
    dosya = ayar_klasoru() / "eklentiler" / f"{ad}.py"
    if dosya.exists():
        raise Hata(f"zaten var: {dosya}")
    dosya.parent.mkdir(parents=True, exist_ok=True)
    dosya.write_text(SABLON.format(ad=ad), encoding="utf-8")
    return dosya


def kapat_ac(ad: str, kapat: bool, k: Kesif) -> str:
    if kapat and ad not in k.araclar:
        raise Hata(f"böyle bir araç yok: {ad}")
    veri = ayar_oku()
    kapali = set(veri.get("kapali", []))
    (kapali.add if kapat else kapali.discard)(ad)
    veri["kapali"] = sorted(kapali)
    ayar_yaz(veri)
    return f"{ad} {'kapatıldı (menüde görünmez)' if kapat else 'açıldı'}"


# --- menü ----------------------------------------------------------------------

def arac_menusu(arac: Arac, b: Baglam) -> None:
    while True:
        print(f"\n=== {arac.ad} · {arac.baslik} ===")
        if arac.aciklama:
            print(arac.aciklama)
        if engel := arac.engel():
            print(f"kullanılamıyor: {engel}")
            return
        for i, e in enumerate(arac.eylemler, 1):
            print(f"  {i}) {e.ad:<12} {e.aciklama}")
        print("  0) geri")
        s = b.sor("Seçim: ")
        if s in ("", "0", "q"):
            return
        if s.isdigit() and 1 <= int(s) <= len(arac.eylemler):
            eylem_calistir(arac, arac.eylemler[int(s) - 1], b)
        elif e := arac.eylem(s):
            eylem_calistir(arac, e, b)
        else:
            print("Geçersiz seçim.")


def menu(k: Kesif, b: Baglam) -> int:
    if not b.etkilesimli:
        print("\n".join(liste_metni(k)))
        return 0
    while True:
        acik = k.acik()
        print("\n=== bakim ===")
        print("  d) durum raporu (bütün araçlar)")
        print("  t) temizlik (bütün araçlar, her adım ayrı onaylı)")
        for i, a in enumerate(acik, 1):
            ek = f"  (kullanılamaz: {e})" if (e := a.engel()) else ""
            print(f"  {i}) {a.ad:<10} {a.baslik}{ek}")
        print("  l) liste, kapalı araçlar ve eklenti hataları")
        print("  0) çıkış")
        s = b.sor("Seçim: ").lower()
        if s in ("", "0", "q"):
            return 0
        if s == "d":
            hepsinde_calistir(k, "durum", b)
        elif s == "t":
            hepsinde_calistir(k, "temizle", b)
        elif s == "l":
            print("\n".join(liste_metni(k)))
            print(f"\nayar: {ayar_klasoru() / 'ayar.json'}")
        elif s.isdigit() and 1 <= int(s) <= len(acik):
            arac_menusu(acik[int(s) - 1], b)
        elif s in k.araclar:
            arac_menusu(k.araclar[s], b)
        else:
            print("Geçersiz seçim.")


# --- komut satırı ----------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    for akis in (sys.stdout, sys.stderr):
        if hasattr(akis, "reconfigure"):
            akis.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    evet = False
    bekle = False
    for bayrak in ("--evet", "-y"):
        while bayrak in argv:
            argv.remove(bayrak)
            evet = True
    while "--bekle" in argv:  # yönetici penceresinde sonunda Enter bekle
        argv.remove("--bekle")
        bekle = True
    metin = "--metin" in argv  # arayüz yerine numaralı metin menüsü
    argv = [a for a in argv if a != "--metin"]
    if argv and argv[0] in ("-h", "--help", "yardim"):
        print(__doc__.strip())
        return 0
    try:
        k = kesfet()
        kod = _komut(k, argv, evet, metin)
    except Hata as e:
        print(f"bakim: {e}", file=sys.stderr)
        kod = 1
    if bekle:
        try:
            input("\nBitti, kapatmak için Enter")
        except EOFError:
            pass
    return kod


def arayuz_modulu():
    """bakim/arayuz.py'yi dosya yoluyla ve kendine özgü adla yükler: pano eklentisi pano klasörünü sys.path'e
    eklediği için düz `import arayuz` pano'nun arayuz.py'sini getirir. Textual yoksa ImportError."""
    ad = "bakim_arayuz"
    if ad in sys.modules:
        return sys.modules[ad]
    sys.modules.setdefault("merkez", sys.modules[__name__])  # arayüz `import merkez` ile bu modülü görsün
    spec = importlib.util.spec_from_file_location(ad, BURASI / "arayuz.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    sys.modules[ad] = modul
    return modul


def arayuz_ac() -> int | None:
    """Terminaldeysek Textual arayüzünü açar. Textual bu Python'da yoksa kurulumun venv'iyle yeniden başlatır
    (bakim'in başlatıcısı venv'siz çalışır). Hiçbiri olmazsa None: metin menüsüne düşülür."""
    if not (sys.stdin and sys.stdin.isatty() and sys.stdout.isatty()):
        return None
    try:
        arayuz = arayuz_modulu()
    except ImportError:
        venv = KOK / "venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
        if venv.exists() and Path(sys.executable).resolve() != venv.resolve() and not os.environ.get("BAKIM_VENVDE"):
            import subprocess  # noqa: PLC0415
            return subprocess.call([str(venv), str(BURASI)], env={**os.environ, "BAKIM_VENVDE": "1"})
        return None
    return arayuz.calistir()


def _komut(k: Kesif, argv: list[str], evet: bool, metin: bool = False) -> int:
    if not argv:
        if not metin and not evet and (kod := arayuz_ac()) is not None:
            return kod
        return menu(k, Baglam(evet=evet))
    ilk, kalan = argv[0], argv[1:]
    if ilk == "liste":
        print("\n".join(liste_metni(k)))
        return 0
    if ilk in ("kapat", "ac"):
        if not kalan:
            raise Hata(f"kullanım: bakim {ilk} ARAÇ")
        print(kapat_ac(kalan[0], ilk == "kapat", k))
        return 0
    if ilk == "yeni":
        if not kalan:
            raise Hata("kullanım: bakim yeni AD")
        dosya = yeni_eklenti(kalan[0])
        print(f"şablon yazıldı: {dosya}\nDüzenle, sonra: bakim {kalan[0]}")
        return 0
    if ilk == "ayar":
        print(f"ayar dosyası: {ayar_klasoru() / 'ayar.json'}")
        for kl in eklenti_klasorleri():
            print(f"eklentiler:   {kl}{'' if kl.is_dir() else ' (yok)'}")
        return 0
    if ilk in k.araclar:
        arac = k.araclar[ilk]
        if not kalan:
            b = Baglam(evet=evet)
            if b.etkilesimli:
                arac_menusu(arac, b)
                return 0
            print("\n".join(liste_metni(Kesif(araclar={arac.ad: arac}))))
            return 0
        e = arac.eylem(kalan[0])
        if e is None:
            raise Hata(f"{arac.ad} aracında '{kalan[0]}' eylemi yok: " + ", ".join(x.ad for x in arac.eylemler))
        return eylem_calistir(arac, e, Baglam(evet=evet, args=kalan[1:]))
    # araç adı değilse: eylem adı (durum, temizle, path, ...)
    sahipler = [a for a in k.acik() if a.eylem(ilk)]
    if len(sahipler) == 1:
        return eylem_calistir(sahipler[0], sahipler[0].eylem(ilk), Baglam(evet=evet, args=kalan))
    if sahipler:
        return hepsinde_calistir(k, ilk, Baglam(evet=evet, args=kalan))
    raise Hata(f"bilinmeyen araç ya da eylem: {ilk}  (bakim liste)")


# --- eklentilerin ortak yardımcıları ------------------------------------------------

def gb(bayt: float) -> str:
    return f"{bayt / 1024 ** 3:,.2f} GB"


def boyut(yol: Path) -> int:
    """Silinince açılacak yer. Sabit bağlantılı (hard link) bir dosya, bütün bağlantıları bu klasörün içindeyse
    bir kez sayılır; dışarıda da bağlantısı varsa (ör. uv önbelleği ↔ venv'ler) silmek yer açmaz, sayılmaz."""
    if yol.is_file():
        st = yol.stat()
        return st.st_size if st.st_nlink <= 1 else 0
    toplam = 0
    baglantili: dict[tuple[int, int], list[int]] = {}  # (aygıt, inode) -> [görülen, bağlantı sayısı, boyut]
    for kok, _, dosyalar in os.walk(yol):
        for d in dosyalar:
            try:
                st = os.lstat(os.path.join(kok, d))
            except OSError:
                continue
            if st.st_nlink <= 1 or not st.st_ino:
                toplam += st.st_size
            else:
                kayit = baglantili.setdefault((st.st_dev, st.st_ino), [0, st.st_nlink, st.st_size])
                kayit[0] += 1
    return toplam + sum(b for gorulen, n, b in baglantili.values() if gorulen >= n)


def cop_klasoru() -> Path:
    """Silinenler önce buraya taşınır: ~/.trash/<tarih> (kalıcı silme: bakim sistem cop)."""
    from datetime import date
    return Path.home() / ".trash" / date.today().isoformat()


def cope_tasi(yol: Path, alt: str = "") -> Path:
    hedef_klasor = cop_klasoru() / alt if alt else cop_klasoru()
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    hedef = hedef_klasor / yol.name
    if hedef.exists():
        from datetime import datetime
        hedef = hedef_klasor / f"{datetime.now():%H%M%S}_{yol.name}"
    shutil.move(str(yol), str(hedef))
    return hedef


def kardes_yolu(ad: str) -> Path:
    """<kök>/pano, <kök>/devir gibi kardeş araç klasörü."""
    return KOK / ad


_MALIYET_DERECE = {"dusuk": 1, "orta": 2, "yuksek": 3}


def yeniden_olusturma_maliyeti(ad: str) -> str:
    kucuk = (ad or "").lower()
    if any(k in kucuk for k in ("node_modules", "venv", ".venv", "docker", "wsl", "vhdx")):
        return "yuksek"
    if any(k in kucuk for k in ("build", "dist", "target", ".next", ".nuxt", "out")):
        return "orta"
    return "dusuk"


def maliyet_sirala(adaylar: list[dict]) -> list[dict]:
    """Temizlik adaylarını yeniden oluşturma maliyetine göre sıralar (Y74)."""
    return sorted(
        ({**a, "maliyet": a.get("maliyet") or yeniden_olusturma_maliyeti(a.get("ad") or a.get("yol", ""))} for a in adaylar),
        key=lambda x: (_MALIYET_DERECE.get(x["maliyet"], 2), -(x.get("boyut") or 0)),
    )


def haric_nedenleri(kok: Path, klasorler: list[str], haric: list[str] | tuple = ()) -> list[dict]:
    """Hariç tutulan klasörlerin neden korunduğunu açıklar (Y76)."""
    sonuc = []
    for ad in klasorler:
        p = Path(kok) / ad
        if ad == ".git":
            neden = "Git depo geçmişi korunur"
        elif ad in haric:
            neden = "Ayarda hariç tutuldu"
        elif p.is_symlink():
            neden = "Sembolik bağlantı silinmez"
        elif ad.startswith("."):
            neden = "Gizli yapılandırma klasörü"
        elif ad.lower() in ("src", "app", "lib", "docs"):
            neden = "Kaynak kod klasörü"
        else:
            neden = "Yeniden üretilen bir çıktı olarak tanınmıyor"
        sonuc.append({"klasor": ad, "neden": neden})
    return sonuc


def alan_karsilastir(tahmini: int, gercek: int) -> dict:
    """Tahmini ve gerçekten açılan disk alanını karşılaştırır (Y79)."""
    fark = gercek - tahmini
    oran = round((gercek / tahmini) * 100, 1) if tahmini > 0 else (100.0 if gercek == 0 else 0.0)
    return {"tahmini": tahmini, "gercek": gercek, "fark": fark, "oran": oran}


def basarisizlari_yeniden_dene(sonuclar: list[dict], calistirici: Callable[[dict], bool]) -> list[dict]:
    """Yalnızca başarısız temizlik adımlarını ayrı yeniden dener (Y80)."""
    guncel = []
    for s in sonuclar:
        if s.get("basarili"):
            guncel.append(dict(s))
        else:
            ok = bool(calistirici(s))
            guncel.append({**s, "basarili": ok, "deneme": s.get("deneme", 1) + 1})
    return guncel


def aktif_klasorleri_koru(adaylar: list[dict], aktif_projeler: list[str | Path]) -> tuple[list[dict], list[dict]]:
    """Çalışan projelerin kullandığı klasörleri temizlik adaylarından ayırır (Y75)."""
    aktif = [Path(p).resolve() for p in aktif_projeler]
    uygun, korunan = [], []
    for a in adaylar:
        yol = Path(a["yol"]).resolve()
        if any(yol == k or yol.is_relative_to(k) for k in aktif):
            korunan.append({**a, "neden": "Çalışan proje klasörü"})
        else:
            uygun.append(a)
    return uygun, korunan


def aday_dogrula(yol: Path, onceki_mtime: float, onceki_boyut: int) -> dict:
    """Silme öncesinde adayın değişip değişmediğini yeniden doğrular (Y77)."""
    p = Path(yol)
    if not p.exists():
        return {"gecerli": False, "neden": "Klasör/dosya artık yok"}
    st = p.stat()
    if abs(st.st_mtime - onceki_mtime) > 1e-3 or (p.is_file() and st.st_size != onceki_boyut):
        return {"gecerli": False, "neden": "Tarama sonrasında değişmiş"}
    return {"gecerli": True, "neden": ""}


def geri_donusume_tasi(yol: Path) -> Path:
    """Uygun dosyaları kalıcı silmek yerine geri dönüşüm kutusuna (~/.trash) taşır (Y78)."""
    return cope_tasi(Path(yol), alt="geri-donusum")
