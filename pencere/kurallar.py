"""İzin kuralları ve yasaklar (OpenCode'un izin kurallarından ve politikalarından).

Projeye özel kural: onay kartındaki "Bu projede hep izin ver" ile kaydedilen desen. Eşleşen istek kart
gösterilerek ama sorulmadan geçer. Silme, proje dışı, push gibi otomatik onayın bıraktığı adımlara uygulanmaz.

Yasak: hangi asistan, hangi mod ve hangi proje kuralı olursa olsun sormadan reddedilir. Yerleşik yasaklar
ve kullanıcının eklediği yasaklar vardır. Proje kuralı bir yasağı kaldıramaz.

Desen: `*` her şeyle (`/` dahil), `?` tek karakterle eşleşir. " *" ile biten komut deseni komutun yalın
halini de kapsar (`git status *` → `git status`). Birleşik komutlar (`a && b`, `a; b`, `a | b`) parçalara
ayrılır: bir parça yasaksa komut yasaktır; izin için her parçanın bir kurala uyması gerekir.
Yalnızca standart kütüphane."""
import re
import time
from pathlib import Path

from .sohbet_ek import Hata

TURLER = ("komut", "dosya", "arac")
YERLESIK_YASAKLAR = (
    {"tur": "komut", "desen": "git push *--force*", "neden": "Uzak dalın geçmişini siler."},
    {"tur": "komut", "desen": "git push *-f", "neden": "Uzak dalın geçmişini siler."},
    {"tur": "komut", "desen": "git push *-f *", "neden": "Uzak dalın geçmişini siler."},
    {"tur": "komut", "desen": "rm -rf /", "neden": "Diskin tamamını siler."},
    {"tur": "komut", "desen": "rm -rf /*", "neden": "Diskin tamamını siler."},
    {"tur": "komut", "desen": "rm -rf ~*", "neden": "Ev klasörünü siler."},
    {"tur": "komut", "desen": "Format-Volume*", "neden": "Diski biçimlendirir."},
    {"tur": "komut", "desen": "mkfs*", "neden": "Diski biçimlendirir."},
    {"tur": "komut", "desen": "dd * of=/dev/*", "neden": "Diske doğrudan yazar."},
)
AYIRICI = re.compile(r"\s*(?:&&|\|\||;|\||\r?\n)\s*")
KABUK_ICI = re.compile(r"\$\(|`|<\(|>")  # alt kabuk ve yönlendirme: izin kuralıyla geçmez, sorulur
IKI_KELIME = {"git", "npm", "npx", "pnpm", "yarn", "bun", "python", "python3", "py", "pip", "uv", "cargo", "go",
              "dotnet", "make", "docker", "kubectl", "gradle", "mvn", "deno", "node", "pytest", "composer"}
EN_UZUN = 300


class KuralHatasi(ValueError):
    pass


def _ifade(desen, komut):
    govde = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in desen)
    return re.compile(f"^{govde}$", re.I | re.S if komut else re.S)


def desen_uyar(desen, metin, komut=False):
    if komut:
        desen, metin = " ".join(desen.split()), " ".join(metin.split())
    if _ifade(desen, komut).match(metin):
        return True
    return komut and desen.endswith(" *") and _ifade(desen[:-2], komut).match(metin) is not None


def parcalar(komut):
    return [p for p in AYIRICI.split((komut or "").strip()) if p]


def hedef(izin_turu, oge):
    """Kuralın karşılaştırıldığı metin: komut satırı, projeye göre dosya yolu ya da araç adı."""
    return str(oge.get("baslik") or "") if izin_turu != "komut" else str(oge.get("baslik") or oge.get("ayrinti") or "")


def yasak_bul(yasaklar, izin_turu, metin):
    """Eşleşen ilk yasak; yoksa None. Komutun her parçası ve tamamı denenir."""
    adaylar = [metin, *parcalar(metin)] if izin_turu == "komut" else [metin]
    for yasak in yasaklar:
        if yasak.get("tur") == izin_turu and any(desen_uyar(yasak["desen"], a, izin_turu == "komut") for a in adaylar):
            return yasak
    return None


def izin_bul(kurallar, izin_turu, metin):
    """Her parçayı kapsayan kurallar; biri bile kapsanmıyorsa None."""
    secili = [k for k in kurallar if k.get("tur") == izin_turu]
    if not secili or not metin:
        return None
    if izin_turu != "komut":
        return next((k for k in secili if desen_uyar(k["desen"], metin)), None)
    if KABUK_ICI.search(metin):
        return None
    bulunan = []
    for parca in parcalar(metin):
        kural = next((k for k in secili if desen_uyar(k["desen"], parca, True)), None)
        if not kural:
            return None
        bulunan.append(kural)
    return bulunan[0] if bulunan else None


def oneri(izin_turu, oge):
    """Kartta önerilecek desen; önerilemiyorsa None."""
    metin = hedef(izin_turu, oge).strip()
    if not metin or len(metin) > EN_UZUN:
        return None
    if izin_turu != "komut":
        return metin
    if len(parcalar(metin)) != 1 or KABUK_ICI.search(metin):
        return None  # birleşik komut için tek desen önermek fazla geniş olur
    kelimeler = metin.split()
    if len(kelimeler) >= 2 and kelimeler[0].lower() in IKI_KELIME and not kelimeler[1].startswith("-"):
        return f"{kelimeler[0]} {kelimeler[1]} *"
    return f"{kelimeler[0]} *"


def kural_denetle(tur, desen):
    desen = " ".join(str(desen or "").split()) if tur == "komut" else str(desen or "").strip()
    if tur not in TURLER:
        raise KuralHatasi("Bilinmeyen kural türü.")
    if not desen or len(desen) > EN_UZUN:
        raise KuralHatasi("Desen boş ya da çok uzun.")
    if desen.strip("* ?") == "":
        raise KuralHatasi("Her şeyi kapsayan desen kaydedilmez.")
    return desen


class KuralEk:
    """Merkez'e eklenir: kurallar ayar tablosunda "izin_kurallari" ve "yasaklar" adıyla durur."""
    ISLEMLER = ("izin_kurallari", "izin_kurali_yaz", "yasak_yaz")

    @staticmethod
    def _proje_anahtari(yol):
        return Path(yol).resolve().as_posix()

    def _kurallar(self):
        return self.ayar_oku().get("izin_kurallari") or {}

    def _yasaklar(self):
        return [*YERLESIK_YASAKLAR, *(self.ayar_oku().get("yasaklar") or [])]

    def izin_kurallari(self, yol=None):
        return {"proje": self._kurallar().get(self._proje_anahtari(yol), []) if yol else [],
                "yasaklar": self.ayar_oku().get("yasaklar") or [], "yerlesik": list(YERLESIK_YASAKLAR)}

    def izin_kurali_yaz(self, yol, tur, desen, sil=False):
        try:
            desen = kural_denetle(tur, desen)
        except KuralHatasi as hata:
            raise Hata(str(hata)) from hata
        anahtar = self._proje_anahtari(yol)
        with self.kilit:
            hepsi = self._kurallar()
            liste = [k for k in hepsi.get(anahtar, []) if (k["tur"], k["desen"]) != (tur, desen)]
            if not sil:
                liste.append({"tur": tur, "desen": desen, "zaman": time.time()})
            if liste:
                hepsi[anahtar] = liste
            else:
                hepsi.pop(anahtar, None)
            self._ayar("izin_kurallari", hepsi)
        return self.izin_kurallari(yol)

    def yasak_yaz(self, tur, desen, sil=False, neden=""):
        try:
            desen = kural_denetle(tur, desen)
        except KuralHatasi as hata:
            raise Hata(str(hata)) from hata
        with self.kilit:
            liste = [y for y in self.ayar_oku().get("yasaklar") or [] if (y["tur"], y["desen"]) != (tur, desen)]
            if not sil:
                liste.append({"tur": tur, "desen": desen, "neden": str(neden or "")[:200]})
            self._ayar("yasaklar", liste)
        return self.izin_kurallari()

    def _kural_karari(self, kok, mod, izin, oge, engel):
        """("yasak", kural) | ("izin", kural) | ("sor", önerilen desen ya da None)."""
        metin = hedef(izin.tur, oge)
        if yasak := yasak_bul(self._yasaklar(), izin.tur, metin):
            return "yasak", yasak
        if mod == "planla" or engel or oge.get("disarida"):
            return "sor", None
        kurallar = self._kurallar().get(self._proje_anahtari(kok), [])
        if kural := izin_bul(kurallar, izin.tur, metin):
            return "izin", kural
        return "sor", oneri(izin.tur, oge)
