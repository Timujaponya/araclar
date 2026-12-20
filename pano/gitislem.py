"""
pano'nun kendi git işlemleri: hazırlama (stage/unstage), commit, dal değiştirme/oluşturma/silme,
birleştirme, stash, pull/push/fetch ve çakışmalı dosyalar. lazygit'in yerine geçebilecek git ekranı
(gitekran.py) bunları kullanır.

Yalnızca Python standart kütüphanesi. Güvenlik ilkeleri:
- `--force` hiçbir yerde yok: dal silme `git branch -d` (birleşmemişse git reddeder), push zorlamasız,
  pull yalnızca `--ff-only` (dallar ayrıştıysa reddeder, kendiliğinden birleştirme yapmaz).
- Parola sorulmaz (GIT_TERMINAL_PROMPT=0), stdin kapalı, ağ işleri zaman aşımlı; editör açılmaz.
- Okuma işleri `cekirdek` üzerinden yapılır (aynı ayrıştırıcılar, WSL/Windows yol çevirme, git_ortami).
"""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import cekirdek as c
import eylemler as e

AG_ZAMAN_ASIMI = 180  # sn: pull/push
YEREL_ZAMAN_ASIMI = 120
CAKISMA_KODLARI = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
ISARETLER = ("<<<<<<< ", ">>>>>>> ")  # çakışma işaretleri (satır başında)
GIT_ARAYUZU_ORTAMI = "PANO_GIT"  # "pano": Enter/g kendi git ekranını açar; varsayılan "lazygit"


class Cakisma(c.Hata):
    """Birleştirme ya da stash uygulama çakışmayla durdu; dosyalar `dosyalar`da."""

    def __init__(self, mesaj: str, dosyalar: list[str]) -> None:
        self.dosyalar = dosyalar
        super().__init__(mesaj)


# --- çalıştırma --------------------------------------------------------------

def calistir(kok: str | Path, *args: str, zaman_asimi: int = YEREL_ZAMAN_ASIMI) -> subprocess.CompletedProcess:
    """Yazan git çağrısı. Hata vermez; dönüş kodunu çağıran yorumlar."""
    kok = Path(kok)
    ortam = {**os.environ, **c.git_ortami(kok), "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C",
             "GIT_EDITOR": "true", "GIT_MERGE_AUTOEDIT": "no"}
    on = ["git", "-C", str(kok)]
    if c.POSIX and str(kok).startswith("/mnt/"):
        on += ["-c", "core.autocrlf=input"]  # Windows checkout'u: cekirdek.git ile aynı karşılaştırma
    try:
        return subprocess.run([*on, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=ortam, stdin=subprocess.DEVNULL, timeout=zaman_asimi,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError as hata:
        raise c.Hata("git bulunamadı") from hata
    except subprocess.TimeoutExpired as hata:
        raise c.Hata(f"git {args[0]} {zaman_asimi} sn'de bitmedi (parola ya da ağ bekliyor olabilir)") from hata


def _hata_metni(r: subprocess.CompletedProcess) -> str:
    metin = (r.stderr or "").strip() or (r.stdout or "").strip() or "başarısız"
    satirlar = [s for s in metin.splitlines() if s.strip() and not s.startswith("hint:")]
    return "\n".join(satirlar[:8])[:600]


def yaz(kok: str | Path, *args: str, zaman_asimi: int = YEREL_ZAMAN_ASIMI) -> str:
    r = calistir(kok, *args, zaman_asimi=zaman_asimi)
    if r.returncode != 0:
        raise c.Hata(f"git {args[0]}: {_hata_metni(r)}")
    return (r.stdout or "") + (r.stderr or "")


# --- değişiklikler (hazırlanan / hazırlanmamış / çakışan) --------------------

@dataclass
class Dosya:
    yol: str
    kod: str  # porcelain v2 XY ya da "??"
    bolum: str  # "hazir" (index'te), "calisma" (çalışma klasöründe), "cakisma"

    @property
    def harf(self) -> str:
        if self.bolum == "cakisma":
            return self.kod
        if self.kod == "??":
            return "?"
        return self.kod[0] if self.bolum == "hazir" else self.kod[1]

    @property
    def aciklama(self) -> str:
        if self.bolum == "cakisma":
            return "çakışma"
        return {"M": "değişti", "A": "eklendi", "D": "silindi", "R": "yeniden adlandı", "C": "kopyalandı",
                "T": "tür değişti", "?": "yeni"}.get(self.harf, self.harf)


@dataclass
class Degisiklikler:
    hazir: list[Dosya] = field(default_factory=list)
    calisma: list[Dosya] = field(default_factory=list)
    cakisma: list[Dosya] = field(default_factory=list)

    @property
    def bos(self) -> bool:
        return not (self.hazir or self.calisma or self.cakisma)


def degisiklikleri_ayir(durum: c.Durum) -> Degisiklikler:
    """Bir dosya hem hazırlanmış hem de sonra yeniden değişmiş olabilir: iki listede de görünür."""
    d = Degisiklikler()
    for kod, yol in durum.dosyalar:
        if kod in CAKISMA_KODLARI:
            d.cakisma.append(Dosya(yol, kod, "cakisma"))
        elif kod == "??":
            d.calisma.append(Dosya(yol, kod, "calisma"))
        else:
            if kod[0] != ".":
                d.hazir.append(Dosya(yol, kod, "hazir"))
            if len(kod) > 1 and kod[1] != ".":
                d.calisma.append(Dosya(yol, kod, "calisma"))
    return d


def degisiklikler(kok: str | Path) -> tuple[c.Durum, Degisiklikler]:
    durum = c.durum_oku(kok)
    return durum, degisiklikleri_ayir(durum)


def head_var(kok: str | Path) -> bool:
    return bool(c.git(kok, "rev-parse", "--verify", "--quiet", "HEAD", hata_yok=True).strip())


def dosya_farki(kok: str | Path, dosya: Dosya) -> str:
    """Seçili bölüme göre fark: hazırlanan için index-HEAD, çalışma için klasör-index."""
    if dosya.kod == "??":
        return c.fark(kok, dosya.yol, "??")
    if dosya.bolum == "hazir":
        metin = c.git(kok, "diff", "--no-color", "--no-ext-diff", "--cached", "--", dosya.yol, hata_yok=True)
    else:
        metin = c.git(kok, "diff", "--no-color", "--no-ext-diff", "--", dosya.yol, hata_yok=True)
    if dosya.bolum == "cakisma" and not metin.strip():
        metin = c.git(kok, "diff", "--no-color", "--no-ext-diff", "HEAD", "--", dosya.yol, hata_yok=True)
    return metin or "(metin farkı yok: yalnızca kip/izin değişmiş olabilir)"


def cakisma_isaretli(kok: str | Path, yol: str) -> bool:
    """Dosyada hâlâ <<<<<<< / >>>>>>> işareti var mı (çözülmemiş çakışma)."""
    try:
        with open(Path(kok) / yol, encoding="utf-8", errors="replace") as f:
            return any(satir.startswith(ISARETLER) for satir in f)
    except OSError:
        return False  # silinmiş taraf: işaret olamaz


def hazirla(kok: str | Path, yollar: list[str], cakisani_zorla: bool = False) -> str:
    """`git add -A -- yollar`. Çakışmalı dosyada işaret kaldıysa reddeder (yanlışlıkla 'çözüldü' demesin)."""
    if not yollar:
        return "hazırlanacak dosya yok"
    if not cakisani_zorla:
        isaretli = [y for y in yollar if cakisma_isaretli(kok, y)]
        if isaretli:
            raise c.Hata("çakışma işaretleri duruyor (<<<<<<<): " + ", ".join(isaretli[:5])
                         + " · önce dosyayı düzenle")
    yaz(kok, "add", "-A", "--", *yollar)
    return f"{len(yollar)} dosya hazırlandı"


def geri_al_hazirligi(kok: str | Path, yollar: list[str]) -> str:
    """Hazırlığı geri alır; çalışma klasöründeki değişiklik korunur."""
    if not yollar:
        return "geri alınacak dosya yok"
    if head_var(kok):
        yaz(kok, "restore", "--staged", "--", *yollar)
    else:  # henüz commit yok: index'ten çıkar
        yaz(kok, "rm", "--cached", "-r", "-q", "--", *yollar)
    return f"{len(yollar)} dosya hazırlıktan çıkarıldı"


def commit(kok: str | Path, mesaj: str, degistir: bool = False) -> str:
    """Hazırlanan dosyaları commit'ler. degistir=True: son commit'i düzelt (--amend; push'lanmışsa uyarı
    çağırana kalır)."""
    mesaj = mesaj.strip()
    if not mesaj:
        raise c.Hata("commit mesajı boş")
    if not degistir:
        durum, d = degisiklikler(kok)
        if d.cakisma:
            raise c.Hata(f"{len(d.cakisma)} dosyada çakışma çözülmedi")
        if not d.hazir and not birlesme_suruyor(kok):
            raise c.Hata("hazırlanmış dosya yok (önce boşluk ya da a ile hazırla)")
    argv = ["commit", "-q", "-m", mesaj] + (["--amend"] if degistir else [])
    yaz(kok, *argv)
    son = c.son_commit(kok)
    return f"commit: {son.oid} {son.konu}" if son else "commit atıldı"


# --- dallar ------------------------------------------------------------------

def dal_adi_gecerli(kok: str | Path, ad: str) -> bool:
    return calistir(kok, "check-ref-format", "--branch", ad).returncode == 0 and not ad.startswith("-")


def gecerli_dal(kok: str | Path) -> str:
    return c.git(kok, "branch", "--show-current", hata_yok=True).strip()


def dal_degistir(kok: str | Path, ad: str) -> str:
    yaz(kok, "switch", "--no-guess", ad)
    return f"dala geçildi: {ad}"


def dal_olustur(kok: str | Path, ad: str, baslangic: str | None = None, gec: bool = True) -> str:
    ad = ad.strip()
    if not ad or not dal_adi_gecerli(kok, ad):
        raise c.Hata(f"geçersiz dal adı: {ad!r}")
    if gec:
        yaz(kok, "switch", "-c", ad, *([baslangic] if baslangic else []))
        return f"dal oluşturuldu ve geçildi: {ad}"
    yaz(kok, "branch", ad, *([baslangic] if baslangic else []))
    return f"dal oluşturuldu: {ad}"


def dal_sil(kok: str | Path, ad: str) -> str:
    """Yalnızca `git branch -d`: birleşmemiş dalı git reddeder. Zorlama yok."""
    if ad == gecerli_dal(kok):
        raise c.Hata(f"{ad} şu an açık dal: önce başka dala geç")
    r = calistir(kok, "branch", "-d", ad)
    if r.returncode != 0:
        metin = _hata_metni(r)
        if "not fully merged" in metin:
            raise c.Hata(f"{ad} birleştirilmemiş commit'ler içeriyor; silinmedi (zorla silme yok)")
        if "checked out at" in metin or "used by worktree" in metin:
            raise c.Hata(f"{ad} başka bir worktree'de açık; silinmedi")
        raise c.Hata(f"git branch -d: {metin}")
    return f"dal silindi: {ad}"


# --- birleştirme ve çakışma --------------------------------------------------

def git_klasoru(kok: str | Path) -> Path:
    yol = c.git(kok, "rev-parse", "--path-format=absolute", "--git-dir").strip()
    return Path(c.yerel_yol(yol) or yol)


def birlesme_suruyor(kok: str | Path) -> bool:
    try:
        return (git_klasoru(kok) / "MERGE_HEAD").exists()
    except c.Hata:
        return False


def suren_islem(kok: str | Path) -> str:
    """Yarım kalmış işlem: 'birleştirme', 'rebase', 'cherry-pick', 'revert' ya da ''."""
    try:
        g = git_klasoru(kok)
    except c.Hata:
        return ""
    if (g / "MERGE_HEAD").exists():
        return "birleştirme"
    if (g / "rebase-merge").is_dir() or (g / "rebase-apply").is_dir():
        return "rebase"
    if (g / "CHERRY_PICK_HEAD").exists():
        return "cherry-pick"
    if (g / "REVERT_HEAD").exists():
        return "revert"
    return ""


def cakisan_dosyalar(kok: str | Path) -> list[str]:
    return [d.yol for d in degisiklikleri_ayir(c.durum_oku(kok)).cakisma]


def birlestir(kok: str | Path, dal: str) -> str:
    """Seçili dalı açık dala birleştirir (`git merge --no-edit`). Çakışırsa `Cakisma` fırlatır;
    birleştirme yarım kalır, çözüp commit'lemek ya da iptal etmek kullanıcıya kalır."""
    acik = gecerli_dal(kok)
    if not acik:
        raise c.Hata("ayrık HEAD: birleştirmeden önce bir dala geç")
    if dal == acik:
        raise c.Hata("dal kendisiyle birleştirilemez")
    if suren := suren_islem(kok):
        raise c.Hata(f"yarım kalmış {suren} var: önce bitir ya da iptal et")
    r = calistir(kok, "merge", "--no-edit", dal)
    if r.returncode == 0:
        cikti = (r.stdout or "").strip()
        if "Already up to date" in cikti:
            return f"{acik} zaten {dal}'ı içeriyor"
        return f"{dal} → {acik} birleştirildi" + (" (fast-forward)" if "Fast-forward" in cikti else "")
    dosyalar = cakisan_dosyalar(kok) if birlesme_suruyor(kok) else []
    if dosyalar:
        raise Cakisma(f"{len(dosyalar)} dosyada çakışma: çöz, hazırla, commit'le (ya da iptal et)", dosyalar)
    raise c.Hata(f"git merge: {_hata_metni(r)}")


def birlesmeyi_iptal_et(kok: str | Path) -> str:
    if not birlesme_suruyor(kok):
        raise c.Hata("süren bir birleştirme yok")
    yaz(kok, "merge", "--abort")
    return "birleştirme iptal edildi"


# --- stash -------------------------------------------------------------------

@dataclass
class Saklama:
    ref: str  # stash@{0}
    mesaj: str
    zaman: str  # ISO


def stash_ayristir(metin: str) -> list[Saklama]:
    sonuc = []
    for satir in metin.splitlines():
        alan = satir.split("\0")
        if len(alan) >= 3 and alan[0]:
            sonuc.append(Saklama(alan[0], alan[1], alan[2]))
    return sonuc


def stash_listesi(kok: str | Path) -> list[Saklama]:
    return stash_ayristir(c.git(kok, "stash", "list", "--format=%gd%x00%gs%x00%cI", hata_yok=True))


def _stash_ref(ref: str) -> str:
    if not re.fullmatch(r"stash@\{\d+\}", ref):
        raise c.Hata(f"geçersiz stash: {ref}")
    return ref


def stash_kaydet(kok: str | Path, mesaj: str = "", izlenmeyen: bool = True) -> str:
    _, d = degisiklikler(kok)
    if d.bos:
        raise c.Hata("saklanacak değişiklik yok")
    argv = ["stash", "push"] + (["-u"] if izlenmeyen else []) + (["-m", mesaj.strip()] if mesaj.strip() else [])
    yaz(kok, *argv)
    return "değişiklikler saklandı (stash)"


def _stash_uygula(kok: str | Path, ref: str, komut: str) -> str:
    r = calistir(kok, "stash", komut, _stash_ref(ref))
    if r.returncode == 0:
        return f"{ref} " + ("uygulandı" if komut == "apply" else "uygulandı ve listeden çıkarıldı")
    dosyalar = cakisan_dosyalar(kok)
    if dosyalar:
        raise Cakisma(f"{ref} çakışmayla uygulandı (listede duruyor): {len(dosyalar)} dosyayı çöz", dosyalar)
    raise c.Hata(f"git stash {komut}: {_hata_metni(r)}")


def stash_uygula(kok: str | Path, ref: str) -> str:
    return _stash_uygula(kok, ref, "apply")


def stash_al(kok: str | Path, ref: str) -> str:
    """Uygula ve listeden çıkar (pop). Çakışırsa git listeden çıkarmaz."""
    return _stash_uygula(kok, ref, "pop")


def stash_sil(kok: str | Path, ref: str) -> str:
    yaz(kok, "stash", "drop", "-q", _stash_ref(ref))
    return f"{ref} silindi"


# --- uzak: fetch / pull / push -----------------------------------------------

def uzaklar(kok: str | Path) -> list[str]:
    return c.git(kok, "remote", hata_yok=True).split()


def fetch(kok: str | Path) -> str:
    return e.fetch(str(kok))


def pull(kok: str | Path) -> str:
    """`git pull --ff-only`: yalnızca ileri sarar. Dallar ayrıştıysa reddeder; birleştirmeyi kullanıcı seçer."""
    durum = c.durum_oku(kok)
    if not durum.dal:
        raise c.Hata("ayrık HEAD: pull için bir dala geç")
    if not durum.upstream:
        raise c.Hata(f"{durum.dal} bir uzak dalı izlemiyor (ilk push ile kurulur)")
    r = calistir(kok, "pull", "--ff-only", "--no-rebase", zaman_asimi=AG_ZAMAN_ASIMI)
    if r.returncode != 0:
        metin = _hata_metni(r)
        if "Not possible to fast-forward" in metin or "diverging" in metin.lower():
            raise c.Hata(f"{durum.dal} ile {durum.upstream} ayrışmış: kendiliğinden birleştirilmedi; lazygit'te p "
                         "ya da terminalde 'git pull --no-rebase' ile birleştir")
        raise c.Hata(f"git pull: {metin}")
    cikti = (r.stdout or "").strip()
    return "zaten güncel" if "Already up to date" in cikti else f"{durum.dal} güncellendi ({durum.upstream})"


def push(kok: str | Path) -> str:
    """Zorlamasız push. Uzak dal yoksa ilk uzak depoya (origin öncelikli) aynı adla gönderir ve izletir."""
    durum = c.durum_oku(kok)
    if not durum.dal:
        raise c.Hata("ayrık HEAD: push için bir dala geç")
    if durum.upstream:
        argv = ["push"]
    else:
        liste = uzaklar(kok)
        if not liste:
            raise c.Hata("uzak depo yok (git remote add origin <adres>)")
        uzak = "origin" if "origin" in liste else liste[0]
        argv = ["push", "-u", uzak, f"refs/heads/{durum.dal}:refs/heads/{durum.dal}"]
    r = calistir(kok, *argv, zaman_asimi=AG_ZAMAN_ASIMI)
    if r.returncode != 0:
        metin = _hata_metni(r)
        if "rejected" in metin or "non-fast-forward" in metin or "fetch first" in metin:
            raise c.Hata("uzakta senin olmayan commit'ler var: önce pull (p) yap ya da birleştir; zorla push yok")
        raise c.Hata(f"git push: {metin}")
    return f"{durum.dal} gönderildi" + ("" if durum.upstream else f" ({argv[2]}/{durum.dal} izleniyor)")


# --- ayar: hangi git arayüzü -------------------------------------------------

def tercih_edilen_arayuz() -> str:
    """'lazygit' (varsayılan) ya da 'pano'. PANO_GIT ortam değişkeninden."""
    deger = os.environ.get(GIT_ARAYUZU_ORTAMI, "").strip().lower()
    return "pano" if deger in ("pano", "kendi", "ic") else "lazygit"
