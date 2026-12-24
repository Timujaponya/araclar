"""Dosyadan özel komutlar (OpenCode'un .opencode/commands/ klasöründen).

Proje: `<proje>/.araclar/komutlar/*.md`, ekip depoya koyup paylaşır. Kullanıcı: `<kayıt>/komutlar/*.md`.
Alt klasör adın parçası olur (`ekip/inceleme.md` → `/ekip/inceleme`). Aynı adda proje komutu kazanır.

Dosyanın başında isteğe bağlı bilgi bloğu:

    ---
    aciklama: Değişiklikleri incele
    asistan: codex
    ---
    $ARGUMENTS dalındaki değişiklikleri incele. @AGENTS.md kurallarına uy.

`$ARGUMENTS` bütün argümanlara, `$1`, `$2`... sırayla argümanlara dönüşür; tırnak içi tek argümandır.
Yer tutucu yoksa argümanlar boş bir satırdan sonra eklenir. `@dosya` adları gönderimde her mesajdaki gibi
açılır. OpenCode'daki kabuk çıktısı ekleme yoktur: komut dosyası onaysız komut çalıştıramaz.
Proje komutu sembolik bağ olamaz ve proje klasörünün dışından okunmaz.
Yalnızca standart kütüphane."""
import re
import shlex
from pathlib import Path

KLASOR = Path(".araclar") / "komutlar"
EN_FAZLA = 200
EN_BUYUK = 32768
AD = re.compile(r"^[\w.-]+(?:/[\w.-]+)*$")
YER = re.compile(r"\$(ARGUMENTS|[1-9])")


def _bilgi(metin):
    """(bilgi sözlüğü, gövde)"""
    if not metin.startswith("---"):
        return {}, metin
    satirlar = metin.splitlines()
    for i, satir in enumerate(satirlar[1:], 1):
        if satir.strip() == "---":
            bilgi = {}
            for s in satirlar[1:i]:
                anahtar, ayrac, deger = s.partition(":")
                if ayrac:
                    bilgi[anahtar.strip().lower()] = deger.strip().strip("\"'")
            return bilgi, "\n".join(satirlar[i + 1:]).lstrip("\n")
    return {}, metin


def _klasorden(klasor, kaynak, sinir=None):
    """`sinir` verilirse sembolik bağlar ve o klasörün dışına çıkan dosyalar atlanır; depo güvenilir sayılmaz."""
    bulunan = {}
    if not klasor.is_dir():
        return bulunan
    for yol in sorted(klasor.rglob("*.md"))[:EN_FAZLA]:
        ad = yol.relative_to(klasor).with_suffix("").as_posix()
        if sinir and (yol.is_symlink() or not yol.resolve().is_relative_to(sinir)):
            continue
        if not AD.match(ad) or not yol.is_file() or yol.stat().st_size > EN_BUYUK:
            continue
        try:
            bilgi, govde = _bilgi(yol.read_text("utf-8", errors="replace"))
        except OSError:
            continue
        if govde.strip():
            bulunan[ad] = {"ad": ad, "kaynak": kaynak, "sablon": govde,
                           "aciklama": bilgi.get("aciklama") or bilgi.get("description") or govde.strip().splitlines()[0][:90],
                           "asistan": bilgi.get("asistan") or bilgi.get("agent") or ""}
    return bulunan


def komutlar(kok, kullanici):
    """Ada göre sıralı komutlar; proje komutu aynı adlı kullanıcı komutunu gizler."""
    hepsi = {**_klasorden(Path(kullanici) / "komutlar", "kullanici"), **_klasorden(Path(kok) / KLASOR, "proje", Path(kok).resolve())}
    return [hepsi[a] for a in sorted(hepsi)]


def doldur(sablon, argumanlar):
    argumanlar = (argumanlar or "").strip()
    try:
        ayrac = shlex.shlex(argumanlar, posix=True)
        ayrac.whitespace_split, ayrac.commenters, ayrac.escape = True, "", ""  # ters bölü Windows yolunun parçası
        parcalar = list(ayrac)
    except ValueError:
        parcalar = argumanlar.split()
    if not YER.search(sablon):
        return sablon.rstrip() + (f"\n\n{argumanlar}" if argumanlar else "")
    return YER.sub(lambda m: argumanlar if m[1] == "ARGUMENTS" else
                   (parcalar[int(m[1]) - 1] if int(m[1]) <= len(parcalar) else ""), sablon)


def cozumle(kok, kullanici, mesaj):
    """Mesaj `/ad argümanlar` biçiminde ve bir komuta uyuyorsa {"metin", "asistan", "ad"}; değilse None."""
    m = re.match(r"^/([\w.-]+(?:/[\w.-]+)*)(?:\s+(.*))?$", (mesaj or "").strip(), re.S)
    if not m:
        return None
    komut = next((k for k in komutlar(kok, kullanici) if k["ad"] == m[1]), None)
    if not komut:
        return None
    return {"ad": komut["ad"], "metin": doldur(komut["sablon"], m[2] or ""), "asistan": komut["asistan"]}
