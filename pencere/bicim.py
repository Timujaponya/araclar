"""Yanıttan sonra değişen dosyaları projenin kendi biçimlendiricisiyle düzeltme (OpenCode'un formatters'ından).

Proje ekranında açılır, varsayılan kapalı. Biçimlendirici yalnızca proje onu gerçekten kullanıyorsa çalışır:
komut PATH'te olmalı ve varsa gereken ayar dosyası projede bulunmalı (ör. Prettier için .prettierrc ya da
package.json'da prettier). Biçimlendirme, turun "sonra" görüntüsünden önce yapılır; böylece Geri al
biçimlendirilmiş hali de geri alır. Yalnızca standart kütüphane."""
import json
import shutil
import subprocess
from pathlib import Path

SURE = 60
EN_FAZLA = 200


def _toml_bolumu(kok, ad):
    for dosya in ("pyproject.toml",):
        try:
            if f"[tool.{ad}" in (Path(kok) / dosya).read_text("utf-8", errors="replace"):
                return True
        except OSError:
            pass
    return False


def _prettier(kok):
    k = Path(kok)
    if any(k.glob(".prettierrc*")) or any(k.glob("prettier.config.*")):
        return True
    try:
        paket = json.loads((k / "package.json").read_text("utf-8"))
    except (OSError, ValueError):
        return False
    return "prettier" in paket or any("prettier" in (paket.get(a) or {}) for a in ("dependencies", "devDependencies"))


# (ad, uzantılar, komut, projede kullanılıyor mu)
BICIMLENDIRICILER = (
    ("ruff", (".py", ".pyi"), ["ruff", "format"], lambda k: _toml_bolumu(k, "ruff") or (Path(k) / "ruff.toml").is_file() or (Path(k) / ".ruff.toml").is_file()),
    ("black", (".py", ".pyi"), ["black", "-q"], lambda k: _toml_bolumu(k, "black")),
    ("prettier", (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".json", ".css", ".scss", ".html", ".vue", ".md", ".yaml", ".yml"),
     ["npx", "--no-install", "prettier", "--write", "--log-level", "warn"], _prettier),
    ("gofmt", (".go",), ["gofmt", "-w"], lambda k: True),
    ("rustfmt", (".rs",), ["rustfmt", "--edition", "2021"], lambda k: (Path(k) / "Cargo.toml").is_file()),
    ("clang-format", (".c", ".h", ".cc", ".cpp", ".hpp"), ["clang-format", "-i"], lambda k: (Path(k) / ".clang-format").is_file()),
    ("dart", (".dart",), ["dart", "format"], lambda k: (Path(k) / "pubspec.yaml").is_file()),
)


def secilenler(kok, dosyalar):
    """[(ad, komut, [dosyalar])]: her dosya için ilk uygun biçimlendirici."""
    gruplar, kalan = [], [d for d in dosyalar if (Path(kok) / d).is_file()][:EN_FAZLA]
    for ad, uzantilar, komut, kullaniliyor in BICIMLENDIRICILER:
        uyan = [d for d in kalan if Path(d).suffix.lower() in uzantilar]
        if not uyan or not shutil.which(komut[0]) or not kullaniliyor(kok):
            continue
        gruplar.append((ad, [shutil.which(komut[0]), *komut[1:]], uyan))
        kalan = [d for d in kalan if d not in uyan]
    return gruplar


def uygula(kok, dosyalar):
    """{"bicimlenen": [dosya], "hatalar": [metin]}. Hata turu bozmaz, yalnızca bildirilir."""
    bicimlenen, hatalar = [], []
    for ad, komut, uyan in secilenler(kok, dosyalar):
        try:
            sonuc = subprocess.run([*komut, *uyan], cwd=kok, capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=SURE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError) as hata:
            hatalar.append(f"{ad}: {hata}")
            continue
        if sonuc.returncode == 0:
            bicimlenen += uyan
        else:
            hatalar.append(f"{ad}: " + ((sonuc.stderr or sonuc.stdout).strip().splitlines() or [f"çıkış kodu {sonuc.returncode}"])[-1][:200])
    return {"bicimlenen": bicimlenen, "hatalar": hatalar}
