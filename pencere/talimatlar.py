"""Proje talimat şablonları (CLAUDE.md, AGENTS.md ve özel dosyalar). Yalnızca standart kütüphane."""
from __future__ import annotations

import re
from pathlib import Path

ISARET_BASLA = "# araclar:talimatlar:basla"
ISARET_BITTI = "# araclar:talimatlar:bitti"
MAX_SABLON = 30
MAX_ICERIK = 64_000

VARSAYILAN_SABLONLAR = [
    {
        "ad": "AGENTS.md (Ortak kurallar)",
        "yol": "AGENTS.md",
        "aciklama": "Claude Code, Codex ve Antigravity için ortak proje talimatları",
        "aktif": True,
        "icerik": (
            "# AGENTS.md\n\n"
            "Bu dosya bu projede çalışan tüm yapay zekâ asistanlarının ortak yönergesidir.\n\n"
            "## Kurallar\n\n"
            "- Değişiklik yapmadan önce ilgili dosyaları ve testleri incele.\n"
            "- Mevcut kod stiline, diline ve mimarisine uy.\n"
            "- Davranış değişikliklerine test ekle ve bitirmeden çalıştır.\n"
            "- Commit, push ve dal silme işlemlerini yalnızca açık kullanıcı isteğiyle yap.\n"
        ),
    },
    {
        "ad": "CLAUDE.md (Ortak dosyaya bağlı)",
        "yol": "CLAUDE.md",
        "aciklama": "Claude Code'un AGENTS.md kurallarını otomatik okumasını sağlar",
        "aktif": True,
        "icerik": (
            "@AGENTS.md\n\n"
            "<!-- Claude Code'a özel notları aşağıya ekleyebilirsin. -->\n"
        ),
    },
]

VARSAYILAN_AYAR = {"oto_kur": False, "yerel": True, "uzerine_yaz": False}


def yol_dogrula(yol: str) -> str:
    """Proje içi güvenli göreli dosya yolu döndürür; geçersizse ValueError verir."""
    temiz = (yol or "").strip().replace("\\", "/")
    while temiz.startswith("./"):
        temiz = temiz[2:]
    if not temiz or len(temiz) > 180:
        raise ValueError("Dosya yolu boş veya çok uzun.")
    if temiz.startswith("/") or re.match(r"^[A-Za-z]:", temiz):
        raise ValueError("Yalnızca proje içi göreli yol kullanılabilir (ör. CLAUDE.md, .agents/rules/genel.md).")
    parcalar = [p for p in temiz.split("/") if p]
    if not parcalar or any(p in (".", "..") or p == ".git" for p in parcalar):
        raise ValueError("Geçersiz dosya yolu: üst klasör veya .git kullanılamaz.")
    if any(ch in temiz for ch in '<>:"|?*\x00'):
        raise ValueError("Dosya yolunda geçersiz karakter var.")
    return "/".join(parcalar)


def sablon_dogrula(veri: dict) -> dict:
    yol = yol_dogrula(str(veri.get("yol") or ""))
    ad = str(veri.get("ad") or yol).strip()[:80] or yol
    aciklama = str(veri.get("aciklama") or "").strip()[:200]
    icerik = str(veri.get("icerik") or "")
    if len(icerik) > MAX_ICERIK:
        raise ValueError(f"Şablon içeriği en çok {MAX_ICERIK} karakter olabilir.")
    return {
        "ad": ad,
        "yol": yol,
        "aciklama": aciklama,
        "icerik": icerik,
        "aktif": bool(veri.get("aktif", True)),
    }


def _git_exclude_yolu(kok: Path) -> Path | None:
    git = kok / ".git"
    if git.is_dir():
        return git / "info" / "exclude"
    if git.is_file():
        try:
            satir = git.read_text("utf-8", errors="replace").strip()
            if satir.lower().startswith("gitdir:"):
                hedef = Path(satir.split(":", 1)[1].strip())
                if not hedef.is_absolute():
                    hedef = (kok / hedef).resolve()
                # Worktree ise commondir'e bak
                ortak = hedef / "commondir"
                if ortak.is_file():
                    hedef = (hedef / ortak.read_text("utf-8").strip()).resolve()
                return hedef / "info" / "exclude"
        except OSError:
            return None
    return None


def _exclude_ekle(kok: Path, yollar: list[str]) -> list[str]:
    if not yollar:
        return []
    hedef = _git_exclude_yolu(kok)
    if hedef is None:
        return []
    hedef.parent.mkdir(parents=True, exist_ok=True)
    mevcut = hedef.read_text("utf-8", errors="replace") if hedef.is_file() else ""
    eski_blok = []
    if ISARET_BASLA in mevcut and ISARET_BITTI in mevcut:
        bas = mevcut.index(ISARET_BASLA)
        son = mevcut.index(ISARET_BITTI) + len(ISARET_BITTI)
        ic = mevcut[bas + len(ISARET_BASLA):mevcut.index(ISARET_BITTI)]
        eski_blok = [s.strip() for s in ic.splitlines() if s.strip() and not s.strip().startswith("#")]
        mevcut = (mevcut[:bas].rstrip() + "\n" + mevcut[son:].lstrip()).strip()
    birlesik = sorted(dict.fromkeys([*eski_blok, *yollar]))
    blok = "\n".join([ISARET_BASLA, *birlesik, ISARET_BITTI])
    yeni = ((mevcut + "\n\n") if mevcut else "") + blok + "\n"
    hedef.write_text(yeni, encoding="utf-8", newline="\n")
    return birlesik


def kur(
    kok: Path,
    sablonlar: list[dict],
    *,
    uygula: bool = True,
    yerel: bool = True,
    uzerine_yaz: bool = False,
) -> dict:
    """Aktif şablonları proje klasörüne önizler veya yazar."""
    kok = Path(kok).resolve()
    if not kok.is_dir():
        raise ValueError("Proje klasörü bulunamadı.")
    yazilan: list[dict] = []
    atlanan: list[dict] = []
    for ham in sablonlar:
        s = sablon_dogrula(ham)
        if not s["aktif"]:
            continue
        hedef = (kok / s["yol"]).resolve()
        if not hedef.is_relative_to(kok):
            raise ValueError(f"Hedef klasör dışına çıkıyor: {s['yol']}")
        var = hedef.is_file()
        if var and not uzerine_yaz:
            atlanan.append({"yol": s["yol"], "ad": s["ad"], "neden": "Dosya zaten var"})
            continue
        durum = "guncellendi" if var else "olusturuldu"
        if uygula:
            hedef.parent.mkdir(parents=True, exist_ok=True)
            hedef.write_text(s["icerik"], encoding="utf-8", newline="\n")
        yazilan.append({"yol": s["yol"], "ad": s["ad"], "durum": durum})
    dislanan = _exclude_ekle(kok, [x["yol"] for x in yazilan]) if (uygula and yerel and yazilan) else []
    return {
        "yol": str(kok),
        "uygula": uygula,
        "yazilan": yazilan,
        "atlanan": atlanan,
        "yerel_dislanan": dislanan,
    }
