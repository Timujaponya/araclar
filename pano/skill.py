"""Yerel skill kütüphanesi, keşif ve proje kurulumu. Yalnızca standart kütüphane."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

import cekirdek as c

AJANLAR = {"codex": "Codex", "claude": "Claude Code", "antigravity": "Antigravity"}
ORTAK = ("codex", "antigravity")
KOKLER = {".agents/skills": ORTAK, ".claude/skills": ("claude",),
          ".agent/skills": ("antigravity",), ".codex/skills": ("codex",)}
GENEL = {".agents/skills": ("codex",), ".codex/skills": ("codex",),
         ".claude/skills": ("claude",), ".gemini/config/skills": ("antigravity",),
         ".gemini/antigravity/skills": ("antigravity",)}
EKLENTILER = {".claude/plugins/cache": "claude", ".codex/plugins/cache": "codex",
              ".gemini/config/plugins": "antigravity"}


def etiket(ajanlar):
    return " · ".join(AJANLAR[a] for a in ajanlar)


def ad_dogrula(ad):
    if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", ad) or len(ad) > 64
            or re.fullmatch(r"con|prn|aux|nul|com[0-9]|lpt[0-9]|devir", ad)):
        raise c.Hata("Ad 1–64 küçük İngilizce harf, rakam ve aralarda tire içermeli. Ayrılmış ad kullanma.")


def kayit(ad, aciklama, kategori, metin, ajanlar):
    ad_dogrula(ad)
    if not metin.strip() or not aciklama.strip() or len(aciklama.strip()) > 1024:
        raise c.Hata("Talimat ve kısa açıklama (en çok 1024 karakter) gerekli.")
    if not ajanlar or not set(ajanlar) <= AJANLAR.keys():
        raise c.Hata("En az bir geçerli asistan seç.")
    return dict(aciklama=aciklama.strip(), kategori=kategori.strip() or "Genel",
                metin=metin.strip(), ajanlar=[a for a in AJANLAR if a in ajanlar])


def oku(ayar=None):
    dosya = (ayar or c.ayar_dosyasi()).with_name("skills.json")
    try:
        veri = json.loads(dosya.read_text("utf-8"))
        for ad, bilgi in veri["skiller"].items():
            kayit(ad, **bilgi)
        for ad, secim in veri["presetler"].items():
            if not ad or not isinstance(secim, list) or not secim or not set(secim) <= veri["skiller"].keys():
                raise ValueError("Geçersiz preset")
        if veri.get("varsayilan") and veri["varsayilan"] not in veri["presetler"]:
            raise ValueError("Varsayılan preset bulunamadı")
        return veri
    except FileNotFoundError:
        return {"skiller": {}, "presetler": {}, "varsayilan": ""}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as hata:
        raise c.Hata(f"Kütüphane okunamadı: {dosya} ({hata})") from hata


def yaz(veri, ayar=None):
    dosya = (ayar or c.ayar_dosyasi()).with_name("skills.json")
    if dosya == (ayar or c.ayar_dosyasi()):
        raise c.Hata("Proje listesi ile kütüphane aynı dosya olamaz.")
    try:
        eski = oku(ayar)["skiller"]
    except c.Hata:
        eski = {}  # bozuk kütüphane yeni içerikle onarılıyor
    degisen = {ad: b for ad, b in eski.items() if (y := veri["skiller"].get(ad))
               and (y["metin"], y["aciklama"], y["kategori"]) != (b["metin"], b["aciklama"], b["kategori"])}
    if degisen:
        c.devir.yaz_atomik(_onceki_dosyasi(ayar), json.dumps({**onceki_surumler(ayar), **degisen}, ensure_ascii=False, indent=2) + "\n")
    c.devir.yaz_atomik(dosya, json.dumps(veri, ensure_ascii=False, indent=2) + "\n")


def _onceki_dosyasi(ayar=None):
    return (ayar or c.ayar_dosyasi()).with_name("skills-onceki.json")


def onceki_surumler(ayar=None):
    """{ad: son güncellemeden önceki bilgi}. Yalnızca geçerli kayıtlar."""
    try:
        veri = json.loads(_onceki_dosyasi(ayar).read_text("utf-8"))
        return {ad: kayit(ad, **b) for ad, b in veri.items()}
    except (OSError, ValueError, TypeError, AttributeError, c.Hata):
        return {}


def onceki_surume_don(ad, ayar=None):
    """Kütüphanedeki talimatı son güncellemeden önceki haline getirir (Y60). Yeniden çağırınca ileri döner."""
    eski = onceki_surumler(ayar).get(ad)
    veri = oku(ayar)
    if not eski or ad not in veri["skiller"]:
        raise c.Hata("Bu skill'in önceki sürümü yok.")
    veri["skiller"][ad] = {**eski, "ajanlar": veri["skiller"][ad]["ajanlar"]}
    yaz(veri, ayar)


def belge(ad, bilgi):
    bilgi = kayit(ad, **bilgi)
    aciklama = json.dumps(bilgi["aciklama"], ensure_ascii=False)
    return f"---\nname: {ad}\ndescription: {aciklama}\n---\n\n{bilgi['metin']}\n"


def ayristir(metin):
    """Yapıştırılan tam SKILL.md içindeki basit üstbilgiyi ayır."""
    es = re.match(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", metin, re.S)
    if not es:
        return "", "", metin
    alanlar = dict(re.findall(r"^(name|description):[ \t]*(.*)$", es[1], re.M))
    return (alanlar.get("name", "").strip().strip("'\""),
            alanlar.get("description", "").strip().strip("'\""), metin[es.end():].strip())


@dataclass
class Satir:
    ad: str
    kategori: str
    ajanlar: tuple
    kaynak: str
    dosya: Path | None = None


def envanter(veri, proje=None, ev=None):
    sonuc = [Satir(ad, b["kategori"], tuple(b["ajanlar"]), "Kütüphane")
             for ad, b in veri["skiller"].items()]
    ev = ev or Path.home()
    kokler = [(ev / k, a, "Kullanıcı") for k, a in GENEL.items()]
    kokler += [(ev / k, (a,), "Eklenti önbelleği") for k, a in EKLENTILER.items()]
    if proje:
        kokler += [(Path(proje) / k, a, "Proje") for k, a in KOKLER.items()]
    for kok, ajanlar, kaynak in kokler:
        for dizin, alt, dosyalar in os.walk(kok):
            # .trash silinenleri, .staging yarım eşitlemeleri tutar; Codex'in .system klasörü gerçekten kuruludur.
            alt[:] = [d for d in alt if d not in (".git", "node_modules", ".venv", "__pycache__", ".trash", ".staging")
                      and not d.startswith(".replaced-")]
            if "SKILL.md" not in dosyalar:
                continue
            yol = Path(dizin)
            if kaynak == "Eklenti önbelleği" and "skills" not in yol.relative_to(kok).parts:
                continue
            kategori = veri["skiller"].get(yol.name, {}).get("kategori")
            kategori = kategori or ("Genel" if yol.parent == kok else yol.parent.name)
            sonuc.append(Satir(yol.name, kategori, ajanlar, kaynak, yol / "SKILL.md"))
            alt.clear()
    return sorted(sonuc, key=lambda s: (s.kategori.casefold(), s.ad.casefold(), s.kaynak))


def sec(veri, preset=None, adlar=None):
    if preset is None and adlar is None:
        preset = veri.get("varsayilan")
    if preset:
        if preset not in veri["presetler"]:
            raise c.Hata(f"Preset bulunamadı: {preset}")
        adlar = veri["presetler"][preset]
    if adlar is None:
        adlar = list(veri["skiller"])
    if not adlar or not set(adlar) <= veri["skiller"].keys():
        raise c.Hata("Kütüphaneden geçerli bir skill seç.")
    return list(dict.fromkeys(adlar))


def hedefler(ajanlar):
    if "claude" in ajanlar:
        yield ".claude/skills"
    if "codex" in ajanlar:
        yield ".agents/skills"
    elif "antigravity" in ajanlar:
        yield ".agent/skills"


def kok_bul(yol):
    try:
        return Path(c.devir.git(Path(yol), "rev-parse", "--show-toplevel")).resolve()
    except c.devir.Hata as hata:
        raise c.Hata(f"Git çalışma klasörü bulunamadı: {hata}") from hata


def ozet(icerik):
    return hashlib.sha256(icerik).hexdigest()


def varsayilani_kur(yol, ayar=None):
    veri = oku(ayar)
    if not veri.get("varsayilan"):
        return ""
    return "\n".join(kur(yol, veri, sec(veri), uygula=True))


def kur(yol, veri, adlar, ajanlar=None, *, uygula=False):
    """Önce bütün hedefleri doğrula. Yalnızca kendi değişmemiş kopyalarını güncelle."""
    kok = kok_bul(yol)
    try:
        git = Path(c.devir.git(kok, "rev-parse", "--absolute-git-dir"))
        dislama = c.devir.dislama_dosyasi(kok)
        kayit = git / "pano-skills.json"
        izler = json.loads(kayit.read_text("utf-8")) if kayit.exists() else {}
        if not isinstance(izler, dict):
            raise c.Hata("Kurulum kaydı bozuk.")
        sonuc, isler, desenler = [str(kok)], [], []
        for ad in sec(veri, adlar=adlar):
            bilgi = veri["skiller"][ad]
            hedef = [a for a in bilgi["ajanlar"] if ajanlar is None or a in ajanlar]
            if not hedef:
                continue
            metin = belge(ad, bilgi)
            for dizin in hedefler(hedef):
                goreli = f"{dizin}/{ad}/SKILL.md"
                dosya = kok / goreli
                if dosya.resolve() != dosya or dosya.is_symlink():
                    raise c.Hata(f"Bağlantılı hedefe yazılamaz: {goreli}")
                eski = dosya.read_bytes() if dosya.exists() else None
                ayni = eski == metin.encode("utf-8")
                if not ayni and eski is not None and izler.get(goreli) != ozet(eski):
                    raise c.Hata(f"Farklı içerik korunuyor: {goreli}. Başka bir ad seç.")
                if not ayni:
                    if c.devir.git(kok, "ls-files", "--", goreli):
                        raise c.Hata(f"Yerel kurulum izlenen dosyayı değiştiremez: {goreli}")
                    desenler.append("/" + goreli)
                    isler.append((dosya, goreli, metin, eski))
                durum = "Aynı" if ayni else "Yeni" if eski is None else "Güncelle"
                sonuc.append(f"{durum} · {goreli}")
        if len(sonuc) == 1:
            raise c.Hata("Seçilen asistanlara uygun skill yok.")
        if any(".agents/skills/" in s for s in sonuc):
            sonuc.append("Ortak .agents klasöründeki skill'leri Antigravity de görebilir.")
        if not uygula or not isler:
            return sonuc
        if desenler:
            mevcut = dislama.read_text("utf-8") if dislama.exists() else ""
            yeni = [d for d in desenler if d not in mevcut.splitlines()]
            if yeni:
                dislama.parent.mkdir(parents=True, exist_ok=True)
                with dislama.open("a", encoding="utf-8", newline="\n") as akis:
                    akis.write("\n# pano skills\n" + "\n".join(yeni) + "\n")
        for dosya, goreli, metin, eski in isler:
            if eski is None:
                dosya.parent.mkdir(parents=True, exist_ok=True)
                with dosya.open("x", encoding="utf-8", newline="\n") as akis:
                    akis.write(metin)
            else:
                if dosya.read_bytes() != eski:
                    raise c.Hata(f"Kurulum sırasında değişti: {goreli}")
                c.devir.yaz_atomik(dosya, metin)
            izler[goreli] = ozet(metin.encode("utf-8"))
            c.devir.yaz_atomik(kayit, json.dumps(izler, indent=2))
        return sonuc
    except (OSError, ValueError, c.devir.Hata) as hata:
        raise c.Hata(f"Skill kurulamadı: {hata}") from hata


def acik_mi(kok, ad, ajan):
    return any((Path(kok) / dizin / ad / "SKILL.md").is_file() for dizin, ajanlar in KOKLER.items() if ajan in ajanlar)


def kaldir(yol, ad, ajan):
    """Kütüphaneden kurulan kopyayı projeden kaldırır. Değiştirilmiş ya da projeye ait dosyaya dokunmaz."""
    ad_dogrula(ad)
    kok = kok_bul(yol)
    if ajan == "antigravity" and (kok / ".agents/skills" / ad / "SKILL.md").is_file():
        raise c.Hata("Antigravity bu skill'i Codex ile ortak klasörden okuyor. Codex'te kapatınca ikisinde de kapanır.")
    try:
        kayit = Path(c.devir.git(kok, "rev-parse", "--absolute-git-dir")) / "pano-skills.json"
        izler = json.loads(kayit.read_text("utf-8")) if kayit.exists() else {}
        silinecek = []
        for dizin, ajanlar in KOKLER.items():
            goreli = f"{dizin}/{ad}/SKILL.md"
            dosya = kok / goreli
            if ajan not in ajanlar or not dosya.is_file():
                continue
            if dosya.resolve() != dosya or izler.get(goreli) != ozet(dosya.read_bytes()):
                raise c.Hata(f"Bu dosya kütüphaneden kurulmamış ya da sonradan değişmiş, korunuyor: {goreli}")
            silinecek.append((dosya, goreli))
        for dosya, goreli in silinecek:
            dosya.unlink()
            if not any(dosya.parent.iterdir()):
                dosya.parent.rmdir()
            izler.pop(goreli)
            c.devir.yaz_atomik(kayit, json.dumps(izler, indent=2))
    except (OSError, ValueError, c.devir.Hata) as hata:
        raise c.Hata(f"Skill kapatılamadı: {hata}") from hata


def talimat_karsilastir(metin_a: str, metin_b: str) -> list[dict]:
    """Aynı adlı iki talimat dosyasını yan yana satır bazında karşılaştırır (Y52)."""
    a = (metin_a or "").splitlines()
    b = (metin_b or "").splitlines()
    satirlar = []
    for _, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        for k in range(max(i2 - i1, j2 - j1)):  # araya giren satır sonrakileri farklı göstermesin
            sa = a[i1 + k] if i1 + k < i2 else ""
            sb = b[j1 + k] if j1 + k < j2 else ""
            satirlar.append({"no": len(satirlar) + 1, "a": sa, "b": sb, "farkli": sa != sb or i2 - i1 != j2 - j1 and (i1 + k >= i2 or j1 + k >= j2)})
    return satirlar


def taslak_olustur(ad: str, metin: str, aciklama: str = "") -> str:
    """Yapıştırılan talimattan düzenlenebilir SKILL.md taslağı üretir (Y54)."""
    ad_dogrula(ad)
    govde = (metin or "").strip()
    ozet = (aciklama or (govde.splitlines()[0] if govde else f"{ad} becerisi"))[:140]
    return f"---\nname: {ad}\ndescription: {ozet}\n---\n\n# {ad}\n\n{govde}\n"


def kurulum_plani(ad: str, proje_yolu: Path | None = None, kullanici_yolu: Path | None = None,
                  ajanlar: tuple[str, ...] = ("claude", "codex")) -> list[dict]:
    """Skill kurulumunda proje ve kullanıcı hedeflerini çakışan dosyalarla birlikte listeler (Y55 · Y58)."""
    ad_dogrula(ad)
    plan = []
    hedefler = []
    if proje_yolu is not None:
        hedefler.append(("proje", Path(proje_yolu)))
    if kullanici_yolu is not None:
        hedefler.append(("kullanici", Path(kullanici_yolu)))
    for kapsam, kok in hedefler:
        for dizin, desteklenen in KOKLER.items():
            if not any(a in desteklenen for a in ajanlar):
                continue
            dosya = kok / dizin / ad / "SKILL.md"
            plan.append({
                "kapsam": kapsam,
                "dizin": dizin,
                "hedef": str(dosya),
                "cakisma": dosya.exists(),
            })
    return plan


def paket_kopyala(paketler: dict, kaynak: str, yeni_ad: str, ekle: tuple[str, ...] = (), cikar: tuple[str, ...] = ()) -> dict:
    """Hazır kurulum paketini kopyalayıp özelleştirir (Y56)."""
    if kaynak not in paketler:
        raise c.Hata(f"Paket bulunamadı: {kaynak}")
    mevcut = list(paketler[kaynak])
    yeni = [s for s in mevcut if s not in set(cikar)]
    for s in ekle:
        if s not in yeni:
            yeni.append(s)
    return {**paketler, yeni_ad: yeni}


def paket_etkilenen_projeler(paket_skilleri: list[str], projeler: list[Path]) -> list[dict]:
    """Paket değiştiğinde içindeki skill'leri kullanan projeleri listeler (Y57)."""
    hedef_set = set(paket_skilleri)
    etkilenen = []
    for p in projeler:
        kok = Path(p)
        bulunan = []
        for dizin in KOKLER:
            for ad in hedef_set:
                if (kok / dizin / ad / "SKILL.md").is_file() and ad not in bulunan:
                    bulunan.append(ad)
        if bulunan:
            etkilenen.append({"proje": kok.name, "yol": str(kok), "skiller": sorted(bulunan)})
    return etkilenen


def kurulu_skill_tablosu(kok: Path, ajan: str | None = None, kategori: str | None = None) -> list[dict]:
    """Kurulu Skill'leri asistan ve kategoriyle süzülebilen ortak tabloda listeler (Y51 · Y53)."""
    kok = Path(kok)
    satirlar = []
    for dizin, ajanlar in KOKLER.items():
        if ajan and ajan not in ajanlar:
            continue
        taban = kok / dizin
        if not taban.is_dir():
            continue
        for md in sorted(taban.glob("*/SKILL.md")):
            metin = md.read_text("utf-8", errors="replace")
            kat = "genel"
            for s in metin.splitlines()[:15]:
                if s.lower().startswith("category:"):
                    kat = s.split(":", 1)[1].strip().lower() or "genel"
                    break
            if kategori and kat != kategori.lower():
                continue
            satirlar.append({"ad": md.parent.name, "ajanlar": list(ajanlar), "kategori": kat, "yol": str(md)})
    return satirlar


def kismi_kurulum_yeniden_dene(sonuclar: list[dict], kurucu) -> list[dict]:
    """Kısmi kurulum hatasında yalnızca başarısız hedefleri yeniden dener (Y59)."""
    guncel = []
    for s in sonuclar:
        if s.get("basarili"):
            guncel.append(dict(s))
        else:
            ok = bool(kurucu(s))
            guncel.append({**s, "basarili": ok})
    return guncel


def skill_yedekle(skill_dosyasi: Path) -> Path:
    """Skill güncellemesinden önce önceki sürümün yedeğini alır (Y60)."""
    yedek = skill_dosyasi.with_suffix(".md.yedek")
    yedek.write_bytes(skill_dosyasi.read_bytes())
    return yedek


def skill_geri_al(skill_dosyasi: Path) -> bool:
    """Skill güncellemesini önceki yedeğine döndürür (Y60)."""
    yedek = skill_dosyasi.with_suffix(".md.yedek")
    if not yedek.is_file():
        return False
    skill_dosyasi.write_bytes(yedek.read_bytes())
    yedek.unlink(missing_ok=True)
    return True


# --- Skill dosyaları: hangi asistanda nerede, oluştur, düzenle, kopyala, sil ---
# Kapsam: kullanıcının ev klasörü ya da proje. Eklenti önbelleği yalnızca okunur.
YAZILAN = {"kullanici": {"claude": ".claude/skills", "codex": ".agents/skills", "antigravity": ".gemini/antigravity/skills"},
           "proje": {"claude": ".claude/skills", "codex": ".agents/skills", "antigravity": ".agent/skills"}}
KAPSAM_ADI = {"kullanici": "Kullanıcı", "proje": "Proje", "eklenti": "Eklenti"}


def _tabanlar(proje=None, ev=None):
    """(kapsam, kök, dizin, ajanlar): skill okunan bütün klasörler."""
    ev = Path(ev or Path.home())
    sonuc = [("kullanici", ev, d, a) for d, a in GENEL.items()]
    sonuc += [("eklenti", ev, d, (a,)) for d, a in EKLENTILER.items()]
    if proje:
        sonuc += [("proje", Path(proje), d, a) for d, a in KOKLER.items()]
    return sonuc


def _aciklama(dosya):
    try:
        with open(dosya, encoding="utf-8", errors="replace") as akis:
            bas = akis.read(4096)
    except OSError:
        return ""
    return ayristir(bas)[1]


def konumlar(proje=None, ev=None):
    """Diskteki her skill klasörü. Aynı ad birden çok yerde olabilir."""
    sonuc = []
    for kapsam, kok, dizin, ajanlar in _tabanlar(proje, ev):
        taban = kok / dizin
        for yer, alt, dosyalar in os.walk(taban):
            alt[:] = sorted(d for d in alt if d not in (".git", "node_modules", ".venv", "__pycache__"))
            if "SKILL.md" not in dosyalar:
                continue
            yol = Path(yer)
            alt.clear()
            if kapsam == "eklenti" and "skills" not in yol.relative_to(taban).parts:
                continue
            sonuc.append({"ad": yol.name, "kapsam": kapsam, "goreli": yol.relative_to(kok).as_posix(),
                          "ajanlar": list(ajanlar), "aciklama": _aciklama(yol / "SKILL.md"), "yol": str(yol),
                          "salt_okunur": kapsam == "eklenti"})
    return sorted(sonuc, key=lambda k: (k["ad"].casefold(), k["kapsam"], k["goreli"]))


def konum_bul(kapsam, goreli, proje=None, ev=None, yazilacak=False):
    """İstemciden gelen (kapsam, göreli yol) çiftini bilinen bir skill klasörüne çevirir."""
    if kapsam == "proje" and not proje:
        raise c.Hata("Önce bir proje seç.")
    parcalar = Path(str(goreli or "")).parts
    if not parcalar or ".." in parcalar or Path(str(goreli)).is_absolute():
        raise c.Hata("Geçersiz skill yolu.")
    for k, kok, dizin, ajanlar in _tabanlar(proje, ev):
        if k != kapsam or tuple(Path(dizin).parts) != parcalar[:len(Path(dizin).parts)] or len(parcalar) == len(Path(dizin).parts):
            continue
        yol = kok / Path(*parcalar)
        if not (yol / "SKILL.md").is_file():
            raise c.Hata("Skill bulunamadı. Listeyi yenile.")
        if yazilacak and kapsam == "eklenti":
            raise c.Hata("Eklentiyle gelen skill değiştirilemez. Kopyalayıp kopyasını düzenle.")
        return yol, list(ajanlar)
    raise c.Hata("Geçersiz skill yolu.")


def _cop(ayar=None):
    return (ayar or c.ayar_dosyasi()).with_name("skill-cop")


def _cope_tasi(yol, kapsam, ayar=None):
    """Silinen ya da üzerine yazılan klasörü geri getirilebilsin diye taşır."""
    import shutil
    import time
    hedef = _cop(ayar) / time.strftime("%Y%m%d-%H%M%S") / kapsam / yol.name
    sayi = 1
    while hedef.exists():
        sayi += 1
        hedef = hedef.with_name(f"{yol.name}-{sayi}")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(yol), str(hedef))
    return hedef


def dosya_oku(kapsam, goreli, proje=None, ev=None):
    yol, ajanlar = konum_bul(kapsam, goreli, proje, ev)
    try:
        metin = (yol / "SKILL.md").read_text("utf-8", errors="replace")
        ekler = sorted(p.relative_to(yol).as_posix() for p in yol.rglob("*") if p.is_file() and p.name != "SKILL.md")
    except OSError as hata:
        raise c.Hata(f"Skill okunamadı: {hata}") from hata
    return {"metin": metin[:400_000], "ekler": ekler[:200], "ajanlar": ajanlar, "yol": str(yol)}


def dosya_yaz(kapsam, goreli, metin, proje=None, ev=None, ayar=None):
    """SKILL.md'yi değiştirir. Önceki hali skill çöpüne kopyalanır."""
    yol, _ = konum_bul(kapsam, goreli, proje, ev, yazilacak=True)
    ad, aciklama, govde = ayristir(metin or "")
    if not govde.strip() or not aciklama:
        raise c.Hata("SKILL.md, description içeren bir üstbilgi ve talimat içermeli.")
    if ad and ad != yol.name:
        raise c.Hata(f"Üstbilgideki ad ({ad}) klasör adıyla ({yol.name}) aynı olmalı. Adı değiştirmek için kopyala.")
    try:
        dosya = yol / "SKILL.md"
        yedek = _cop(ayar) / "onceki" / kapsam / Path(goreli) / "SKILL.md"
        yedek.parent.mkdir(parents=True, exist_ok=True)
        yedek.write_bytes(dosya.read_bytes())
        c.devir.yaz_atomik(dosya, metin.replace("\r\n", "\n"))
    except OSError as hata:
        raise c.Hata(f"Skill yazılamadı: {hata}") from hata


def _hedef_klasorler(kapsam, ajanlar, ad, proje=None, ev=None):
    if kapsam not in YAZILAN:
        raise c.Hata("Hedef kullanıcı ya da proje olmalı.")
    if kapsam == "proje" and not proje:
        raise c.Hata("Önce bir proje seç.")
    if not ajanlar or not set(ajanlar) <= AJANLAR.keys():
        raise c.Hata("En az bir geçerli asistan seç.")
    kok = Path(ev or Path.home()) if kapsam == "kullanici" else Path(proje)
    return list(dict.fromkeys(kok / YAZILAN[kapsam][a] / ad for a in AJANLAR if a in ajanlar))


def olustur(ad, aciklama, metin, kapsam, ajanlar, proje=None, ev=None):
    """Kütüphaneye girmeden doğrudan asistanların klasörüne yeni skill yazar."""
    bilgi = kayit(ad, aciklama, "", metin, ajanlar)
    hedefler_ = _hedef_klasorler(kapsam, ajanlar, ad, proje, ev)
    if var := [str(h) for h in hedefler_ if h.exists()]:
        raise c.Hata("Bu adda skill zaten var: " + ", ".join(var))
    try:
        for h in hedefler_:
            h.mkdir(parents=True)
            with (h / "SKILL.md").open("x", encoding="utf-8", newline="\n") as akis:
                akis.write(belge(ad, bilgi))
    except OSError as hata:
        raise c.Hata(f"Skill yazılamadı: {hata}") from hata
    return [str(h) for h in hedefler_]


def kopyala(kapsam, goreli, hedef_kapsam, ajanlar, yeni_ad="", uzerine=False, proje=None, ev=None, ayar=None, hedef_proje=None):
    """Skill klasörünü (ek dosyalarıyla) başka asistana, kapsama ya da yeni bir ada kopyalar."""
    import shutil
    kaynak, _ = konum_bul(kapsam, goreli, proje, ev)
    ad = (yeni_ad or "").strip() or kaynak.name
    ad_dogrula(ad)
    hedefler_ = [h for h in _hedef_klasorler(hedef_kapsam, ajanlar, ad, hedef_proje or proje, ev) if h.resolve() != kaynak.resolve()]
    if not hedefler_:
        raise c.Hata("Skill zaten orada. Başka bir asistan, kapsam ya da ad seç.")
    var = [h for h in hedefler_ if h.exists() or h.is_symlink()]
    if var and not uzerine:
        raise c.Hata("Hedefte aynı adlı skill var: " + ", ".join(map(str, var)))
    try:
        for h in var:
            _cope_tasi(h, hedef_kapsam, ayar)
        for h in hedefler_:
            h.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(kaynak, h, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            if ad != kaynak.name:
                dosya = h / "SKILL.md"
                metin = dosya.read_text("utf-8")
                if es := re.match(r"\A---\r?\n(.*?)\r?\n---", metin, re.S):
                    ust = re.sub(r"^name:[ \t]*.*$", f"name: {ad}", es[1], count=1, flags=re.M)
                    c.devir.yaz_atomik(dosya, metin[:es.start(1)] + ust + metin[es.end(1):])
    except OSError as hata:
        raise c.Hata(f"Skill kopyalanamadı: {hata}") from hata
    return [str(h) for h in hedefler_]


def sil(kapsam, goreli, proje=None, ev=None, ayar=None):
    """Skill klasörünü skill çöpüne taşır; oradan elle geri alınabilir."""
    yol, _ = konum_bul(kapsam, goreli, proje, ev, yazilacak=True)
    try:
        return str(_cope_tasi(yol, kapsam, ayar))
    except OSError as hata:
        raise c.Hata(f"Skill silinemedi: {hata}") from hata
