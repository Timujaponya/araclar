"""Sohbetlerin devir kartları, yarım kalan işler ve ayrı çalışma kopyası. Yalnızca standart kütüphane.

Penceredeki her sohbetin kendi kartı vardır: "<asistan>-<etiket>" (ör. claude-s3f2a1). Sohbette asistan
değişince yenisinin kartı öncekini devralmış olur. Terminaldeki devir aynı kayıtları okur ve devralabilir.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from pano import cekirdek

devir = cekirdek.devir
Hata = (devir.Hata, cekirdek.Hata)
TAZE = 2 * 3600  # bundan eski "aktif" kart için uyarılmaz; asistan çoktan kapanmış olabilir
TEST_KOMUTU = re.compile(r"\b(unittest|pytest|tox|ctest|jest|vitest)\b|\b(npm|pnpm|yarn|bun|cargo|go|dotnet|make|gradlew?|mvn)\b.*\btest", re.I)


def kisalt(metin, boy):
    metin = " ".join((metin or "").split())
    return metin if len(metin) <= boy else metin[:boy - 1] + "…"


def yasi(kart):
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(kart["zaman"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return float("inf")


def asistan_adi(kart_adi):
    """'claude-s3f2a1' ya da 'claude-git' → 'claude'."""
    return kart_adi.partition("-")[0]


def kart_yaz(kok, etiket, ajan, durum, **alanlar):
    """Sohbetin kartını günceller. Git deposu değilse kart tutulmaz."""
    try:
        kok = Path(kok)
        kayit = devir.kayit_klasoru(kok)
        tum, ad = devir.kartlar(kayit), f"{ajan}-{etiket}"
        onceki = {a: k for a, k in tum.items() if a != ad and a.endswith("-" + etiket)}
        kart = dict(tum.get(ad) or {})
        for alan in ("devralan", "devredilen"):
            kart.pop(alan, None)
        kart.update({a: d for a, d in alanlar.items() if d is not None})
        kart.update(devir.git_bilgisi(kok), durum=durum, zaman=devir.simdi(), pencere=True)
        kart["devirler"] = {**kart.get("devirler", {}),
                            **{a: k["zaman"] for a, k in onceki.items() if k.get("zaman") and k.get("durum") != "devredildi"}}
        devir.kart_yaz(kayit, ad, kart)
        return True
    except (*Hata, OSError):
        return False


def kartlar_olur(kok):
    """Git deposu ve en az bir commit var mı? Kart ve ayrı kopya bunu ister."""
    try:
        return bool(devir.git(Path(kok), "rev-parse", "--verify", "HEAD"))
    except (*Hata, OSError):
        return False


def kartlar(kok):
    try:
        return devir.kartlar(devir.kayit_klasoru(Path(kok)))
    except (*Hata, OSError):
        return {}


def disarida_devralan(kok, etiket):
    """Sohbetin işini pencere dışında devralan asistan; yoksa None."""
    tum = kartlar(kok)
    benim = [k for a, k in tum.items() if a.endswith("-" + etiket)]
    if any(k.get("durum") != "devredildi" for k in benim):
        return None
    return next((k["devralan"] for k in benim if not k.get("devralan", "").endswith("-" + etiket)), None)


def klasor(kart):
    yol = kart.get("klasor")
    return str(Path(devir.yerel_klasor(yol)).resolve()) if yol else ""


def disarida_yazan(kok, etiket):
    """Aynı klasörde pencere dışında yakın zamanda çalışan asistanın kart adı."""
    burasi = str(Path(kok).resolve())
    return next((a for a, k in kartlar(kok).items() if k.get("durum") == "aktif" and not a.endswith("-" + etiket)
                 and not k.get("pencere") and yasi(k) < TAZE and klasor(k) == burasi), None)


def dosyada_calisan(tum, yol, etiket):
    """Başka bir çalışma klasöründe aynı dosyayı üstlenmiş etkin kart."""
    for ad, k in tum.items():
        if k.get("durum") == "aktif" and not ad.endswith("-" + etiket) and yasi(k) < TAZE:
            if any(devir.desenler_kesisir(yol, d) for d in [*k.get("alan", []), *k.get("degisen", [])]):
                return ad
    return None


def acik_isler(yollar, etiketler):
    """Pencere dışında başlamış açık işler. etiketler: bu pencerenin kendi sohbetleri."""
    sonuc, gorulen = [], set()
    for kok in yollar:
        try:
            kayit = devir.kayit_klasoru(Path(kok)).resolve()
        except (*Hata, OSError):
            continue
        if kayit in gorulen:
            continue
        gorulen.add(kayit)
        for ad, k in devir.kartlar(kayit).items():
            if k.get("durum") not in ("aktif", "beklemede") or ad.rpartition("-")[2] in etiketler:
                continue
            yol = klasor(k)
            if not yol or not Path(yol).is_dir():
                continue
            sonuc.append({"kart": ad, "ajan": asistan_adi(ad), "yol": yol, "baslik": kisalt(k.get("gorev"), 120) or "(görev yazılmamış)",
                          "durum": k["durum"], "yas": devir.yas(k.get("zaman")), "zaman": k.get("zaman", ""),
                          "kime": k.get("devredilen", "")})
    return sorted(sonuc, key=lambda i: i["zaman"], reverse=True)


def sonradan(kok, kart, simdi):
    """Eski terminal kartlarında değişiklik saati ve commit farkını kullan."""
    from .gerial import degisenler
    if not simdi:
        return []
    once = kart.get("goruntu")
    if once and isinstance(once, dict) and re.fullmatch("[0-9a-f]{7,64}", str(once.get("head"))) and isinstance(once.get("dosyalar"), dict):
        return degisenler(kok, once, simdi)[0]
    yollar = set(simdi["dosyalar"]) - set(kart.get("degisen", []))
    head = kart.get("head", "")
    if re.fullmatch("[0-9a-f]{7,64}", head) and not simdi["head"].startswith(head):
        yollar.update(degisenler(kok, {"head": head, "dosyalar": {}}, simdi)[0])
    try:
        zaman = datetime.fromisoformat(kart["zaman"]).timestamp()
        for yol in simdi["dosyalar"]:
            dosya = Path(kok) / yol
            if dosya.exists() and dosya.stat().st_mtime > zaman:
                yollar.add(yol)
    except (OSError, ValueError, KeyError):
        pass
    return sorted(yollar)


def devir_metni(ad, kart):
    """Devralan asistana giden ilk mesaj. Kullanıcı göndermeden önce görür."""
    parcalar = [f"“{ad}” kartındaki işi devralıyorsun.", f"Görev: {kart.get('gorev') or '(yazılmamış)'}"]
    for alan, etiket in (("sonraki", "Sıradaki adım"), ("test", "Son test"), ("karar", "Açık karar"), ("not", "Not")):
        if kart.get(alan):
            parcalar.append(f"{etiket}: {kart[alan]}")
    parcalar.append(f"Dal: {kart.get('dal', '?')} @ {kart.get('head', '?')}")
    for alan, baslik in (("basarili", "Son başarılı komut"), ("yarim", "Sonucu alınamayan komut"),
                         ("basarisiz", "Son başarısız komut")):
        if kart.get(alan):
            parcalar.append(f"{baslik}: {kart[alan]}")
    if kart.get("degisen_sayisi"):
        ek = " …" if kart["degisen_sayisi"] > 15 else ""
        parcalar.append(f"Commit edilmemiş dosyalar ({kart['degisen_sayisi']}): " + ", ".join(kart.get("degisen", [])[:15]) + ek)
    parcalar.append("Önce git farklarını ve dosyaların güncel halini kontrol et, sonra sıradaki adımdan devam et. "
                    "Devir kaydını pencere güncelliyor, sen kart açma.")
    return "\n".join(parcalar)


def kopya_ac(kok, etiket):
    """Aynı depoda yeni dal ve çalışma klasörü. Commit edilmemiş değişiklikler yeni klasöre gelmez."""
    tepe = Path(devir.git(Path(kok), "rev-parse", "--show-toplevel"))
    hedef, n = tepe.parent / f"{tepe.name}-{etiket}", 2
    while hedef.exists():
        hedef, n = tepe.parent / f"{tepe.name}-{etiket}-{n}", n + 1
    devir.git(tepe, "worktree", "add", "-b", f"sohbet/{hedef.name[len(tepe.name) + 1:]}", str(hedef), "HEAD")
    return str(hedef.resolve())


def yeni_surum(kurulum=Path(__file__).resolve().parent.parent / "kurulum.json"):
    """Kurulu sürüm deponun ana dalından gerideyse uyarı metni. Ağa çıkmaz."""
    try:
        bilgi = json.loads(kurulum.read_text("utf-8"))
        depo = Path(devir.yerel_klasor(bilgi["depo"]))
        ana = cekirdek.ana_dal(depo)
        if not ana or devir.git(depo, "merge-base", bilgi["commit"], ana) != bilgi["commit"]:
            return ""
        if not devir.git(depo, "diff", "--name-only", bilgi["commit"], ana):
            return ""
    except (*Hata, OSError, ValueError, KeyError, TypeError):
        return ""
    return f"Araçlar'ın daha yeni bir sürümü var. Güncellemek için {depo.parent} klasöründe {ana} dalındayken python kur.py yukle çalıştır."


def proje_durumu(ad, yol):
    """Pano'nun proje özeti: [[seviye, metin], ...], en önemlisi başta."""
    oz = cekirdek.proje_ozeti(cekirdek.Proje(ad, cekirdek.saklama_yolu(yol)))
    return {"ad": ad, "yol": yol, "dal": (oz.durum.dal if oz.durum else "") or "",
            "satirlar": [[o.seviye, o.metin] for o in cekirdek.proje_onerileri(oz) if "devir dosyaları" not in o.metin]}
