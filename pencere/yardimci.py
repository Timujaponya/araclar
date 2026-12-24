"""Sohbet penceresi için salt-Python yardımcı çözümleyiciler (komut etkisi, ikili dosya, sır maskeleme, başlık/etiket)."""
from collections import defaultdict
import mimetypes
from pathlib import Path
import re
import time
import traceback


_YIKICI = re.compile(r"(?i)(\b(rm\b|rmdir|rd\b|del\b|erase\b|unlink\b|shred\b|remove-item|format\b|git\s+reset\s+--hard|git\s+clean|"
                     r"git\s+push\s+.*(--force|\s-f\b)|git\s+branch\s+-D\b|git\s+checkout\s+--\s|git\s+restore\b|git\s+stash\s+(drop|clear)\b|"
                     r"drop\s+table|truncate\s+table)|\s-delete\b)")
_DISARI = re.compile(r"(?i)\b(git\s+push|gh\s+(pr|release|repo|issue|api|workflow|run|secret|variable|gist|ssh-key|gpg-key)\b|npm\s+publish|twine\s+upload|docker\s+push|scp\b|rsync\b|ssh\b|"
                     r"curl\b.*\s(-d|-F|-T|--data\S*|--form\S*|--json|--upload-file|-X\s*(POST|PUT|PATCH|DELETE))(\s|=|$)|"
                     r"wget\b.*\s--(post-data|post-file|body-data|body-file|method)\b|"
                     r"(invoke-restmethod|invoke-webrequest|irm|iwr)\b.*\s-(m[a-z]*[\s:]+['\"]?(post|put|patch|delete)|b[a-z]*|inf[a-z]*|form)\b)")
_RISKLI_ARAC = re.compile(r"(?i)(delete|remove|drop|destroy|send|publish|push|merge|deploy|purchase|pay|sil\b|gönder)")
_AG = re.compile(r"(?i)\b(curl|wget|invoke-webrequest|invoke-restmethod|irm|iwr|pip\s+install|npm\s+install|yarn\s+add|git\s+push|git\s+fetch|git\s+pull|gh\s+|ssh\b|scp\b)")
_YAZMA = re.compile(r"(?i)(\s>>?\s|\b(mv|cp|mkdir|touch|chmod|chown|tee|sed\s+-i|set-content|add-content|out-file|new-item|copy-item|move-item|git\s+commit|git\s+checkout|git\s+switch|git\s+merge|git\s+rebase)\b)")
_OKUMA = re.compile(r"(?i)^\s*(ls|dir|pwd|cat|type|head|tail|grep|rg|find|select-string|get-content|get-childitem|git\s+(status|diff|log|branch|show|rev-parse)|python\s+-m\s+unittest|pytest|node\s+--test|npm\s+test|cargo\s+test|go\s+test)\b")

_IKILI_UZANTI = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".pdf", ".zip", ".gz", ".tar", ".7z",
    ".rar", ".exe", ".dll", ".so", ".dylib", ".woff", ".woff2", ".ttf", ".otf", ".mp3", ".mp4",
    ".wav", ".sqlite", ".sqlite3", ".db", ".pyc", ".pyd", ".class", ".jar", ".bin",
}

_ETIKETLER = (
    ("hata", re.compile(r"(?i)\b(hata|bug|fix|düzelt|çök|crash|error|fail|exception|bozuk)\b")),
    ("test", re.compile(r"(?i)\b(test|unittest|pytest|doğrula|sına|kapsam|spec)\b")),
    ("güvenlik", re.compile(r"(?i)\b(güvenlik|security|izin|yetki|parola|token|sır|maske|auth|xss|csrf)\b")),
    ("kurulum", re.compile(r"(?i)\b(kurulum|install|deploy|ci|actions|docker|bağımlılık|paket|path)\b")),
    ("belge", re.compile(r"(?i)\b(belge|readme|rehber|doküman|günlük|mimari|yorum|doc)\b")),
    ("tasarım", re.compile(r"(?i)\b(arayüz|css|tasarım|ekran|renk|tema|buton|düğme|düzen|ui|ux|erişilebilir)\b")),
)

_SIR_DESENLERI = (
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), "[GİZLİ-ANAHTAR]"),
    (re.compile(r"\b(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{25,}|AKIA[0-9A-Z]{16})\b"), "[GİZLİ-ANAHTAR]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[GİZLİ-JWT]"),
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/=-]{16,}"), r"\1[GİZLİ-TOKEN]"),
    (re.compile(r"(?i)(\b(?:api[_-]?key|secret|token|password|parola)\s*[:=]\s*['\"]?)([^\s'\"]{8,})(['\"]?)"), r"\1[GİZLİ]\3"),
)


_DEGER = r"""(?:"[^"]*"|'[^']*'|\S+)"""
_GIT_SECENEK = re.compile(r"""(?i)\bgit(?:\.exe)?["']?(?:\s+(?:(?:-C|-c|--git-dir|--work-tree|--namespace|--config-env|--super-prefix)\s+"""
                          + _DEGER + r"""|--[\w-]+=""" + _DEGER + r"""|-[^\s"']+))*\s+["']?(?=[a-z])""")


def git_sade(komut: str) -> str:
    """Alt komuttan önceki git seçeneklerini atar: `git -C yol push` → `git push`. Yalnız denetim içindir."""
    return _GIT_SECENEK.sub("git ", komut or "")


def komut_etkisi(komut: str) -> dict:
    """Komutun neyi okuyup değiştireceğini kısa açıklama ve rozetle özetler (C45 · C46)."""
    metin = git_sade((komut or "").strip())
    if not metin:
        return {"rozet": "Komut", "aciklama": "Komut ayrıntısı yok.", "risk": "orta"}
    if _YIKICI.search(metin):
        return {"rozet": "Yıkıcı", "aciklama": "Dosya silebilir veya geri alınması zor değişiklik yapabilir.", "risk": "yuksek"}
    if _AG.search(metin):
        return {"rozet": "Ağ erişimi", "aciklama": "Uzak sunucuyla iletişim kurabilir veya paket indirebilir.", "risk": "orta"}
    if _YAZMA.search(metin):
        return {"rozet": "Dosya yazar", "aciklama": "Klasör veya dosya içeriğini değiştirebilir.", "risk": "orta"}
    if _OKUMA.search(metin):
        return {"rozet": "Salt okunur", "aciklama": "Yalnızca okuma, arama veya test çalıştırma işlemi gibi görünüyor.", "risk": "dusuk"}
    return {"rozet": "Komut", "aciklama": "Çalışma klasöründe kabuk komutu çalıştırır.", "risk": "orta"}


def oto_onay_engeli(izin, oge: dict, kok) -> str | None:
    """Otomatik onayda kendiliğinden verilmeyecek iznin nedeni; sorun yoksa None.

    Silme, proje dışı, dışarıya gönderen ve başka işin dosyasına dokunan adımlar her zaman kullanıcıya kalır.
    """
    if izin.tur == "komut":
        metin = git_sade(izin.baslik or izin.ayrinti or "")
        if (oge.get("etki") or komut_etkisi(metin))["risk"] == "yuksek":
            return "Silme ya da geri alınması zor bir komut."
        if _DISARI.search(metin):
            return "Dışarıya gönderen bir komut (push, yayın, uzak sunucu)."
        if izin.klasor:
            try:
                Path(kok, izin.klasor).resolve().relative_to(Path(kok).resolve())
            except (OSError, ValueError):
                return "Proje dışındaki bir klasörde çalışacak."
        return None
    if izin.tur == "dosya":
        if oge.get("disarida"):
            return "Proje dışındaki bir dosya."
        if getattr(izin, "silme", False) or (izin.yeni == "" and oge.get("silinen")):
            return "Dosya siliniyor ya da boşaltılıyor."
        if hassas_dosya(oge.get("baslik", "")) or re.search(r"(^|[\\/])\.git([\\/]|$)", oge.get("baslik", "")):
            return "Sır taşıyabilecek ya da Git'in iç dosyası."
        if oge.get("cakisma"):
            return "Başka bir işin üstünde çalıştığı dosya."
        return None
    if izin.tur == "arac":
        return "Dışarıda iz bırakabilecek bir araç." if _RISKLI_ARAC.search(izin.baslik or "") else None
    return "Bilinmeyen izin türü."


def boyut_metni(boyut: int) -> str:
    if boyut < 1024:
        return f"{boyut} B"
    if boyut < 1024 * 1024:
        return f"{boyut / 1024:.1f} KB"
    return f"{boyut / (1024 * 1024):.1f} MB"


def ikili_bilgi(yol: str | Path) -> dict | None:
    """Dosya ikili ise fark yerine boyut ve tür bilgisi döndürür (Y69)."""
    p = Path(yol)
    uzanti = p.suffix.lower()
    tur = mimetypes.guess_type(str(p))[0] or "application/octet-stream"
    ikili = uzanti in _IKILI_UZANTI
    boyut = 0
    if p.is_file():
        boyut = p.stat().st_size
        if not ikili:
            try:
                parca = p.read_bytes()[:4096]
                ikili = b"\x00" in parca
            except OSError:
                pass
    if not ikili:
        return None
    return {"ikili": True, "boyut": boyut, "boyut_metin": boyut_metni(boyut), "tur": tur}


_HASSAS_DOSYA = re.compile(r"(?i)(^|/)(\.env(?!\.(example|sample|ornek)$)[^/]*|[^/]*\.(pem|key|pfx|p12|jks|keystore)|id_(rsa|dsa|ecdsa|ed25519)|\.netrc|\.npmrc|\.pypirc|credentials(\.json)?)$")


def hassas_dosya(goreli: str) -> bool:
    """Adına göre sır taşıyan dosya. Asistana kendiliğinden gönderilmez."""
    return bool(_HASSAS_DOSYA.search(str(goreli).replace("\\", "/")))


def silme_grupla(yollar: list[str]) -> list[dict]:
    """Birden fazla silme işlemini klasöre göre gruplar (Y62)."""
    gruplar = defaultdict(list)
    for y in yollar:
        p = Path(y)
        klasor = str(p.parent).replace("\\", "/")
        if klasor in ("", "."):
            klasor = "(kök)"
        gruplar[klasor].append(p.name)
    return [{"klasor": k, "dosyalar": sorted(v), "sayi": len(v)} for k, v in sorted(gruplar.items())]


def otomatik_baslik_etiket(mesaj: str) -> tuple[str, str]:
    """İlk mesajdan kısa başlık ve kategori etiketi üretir (C5)."""
    temiz = " ".join((mesaj or "").strip().splitlines()[0].split()) if (mesaj or "").strip() else "Yeni sohbet"
    temiz = re.sub(r"^/[a-zA-Z0-9_-]+\s*", "", temiz) or temiz
    baslik = temiz[:60].rstrip(" ,;:-")
    etiket = "genel"
    for ad, desen in _ETIKETLER:
        if desen.search(mesaj or ""):
            etiket = ad
            break
    return baslik, etiket


def sir_maskele(metin: str) -> tuple[str, int]:
    """Metindeki olası anahtar, token ve parolaları maskeler (C42)."""
    sonuc, toplam = metin or "", 0
    for desen, yerine in _SIR_DESENLERI:
        sonuc, n = desen.subn(yerine, sonuc)
        toplam += n
    return sonuc, toplam


def hata_gunlugu(dosya: Path, kaynak: str, hata: BaseException, sinir: int = 512_000) -> None:
    """Beklenmeyen hatayı maskeleyip dosyaya ekler. Dosya büyüyünce eskisi .1 olur. Kendisi hata vermez."""
    try:
        iz = "".join(traceback.format_exception(type(hata), hata, hata.__traceback__))[-8000:]
        for ev in {str(Path.home()), Path.home().as_posix()}:
            iz = iz.replace(ev, "~")
        if dosya.is_file() and dosya.stat().st_size > sinir:
            dosya.replace(dosya.with_name(dosya.name + ".1"))
        with open(dosya, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} · {kaynak}\n{sir_maskele(iz)[0].rstrip()}\n")
    except (OSError, RuntimeError):
        pass


def hata_gunlugu_oku(dosya: Path, son: int = 10) -> list[str]:
    try:
        metin = dosya.read_text("utf-8", errors="replace")
    except OSError:
        return []
    return [p.strip() for p in re.split(r"(?m)^--- (?=\d{4}-)", metin) if p.strip()][-son:]


def devredilmeyen_izinler(onceki: str, yeni: str, adaptorler: dict) -> list[str]:
    """Asistan değişiminde devredilmeyen izin ve yetenekleri özetler (Y65)."""
    if not onceki or not yeni or onceki == yeni:
        return []
    notlar = ["Bu sohbette verilmiş geçici komut/dosya onayları yeni asistana aktarılmaz."]
    eski_s, yeni_s = adaptorler.get(onceki), adaptorler.get(yeni)
    if eski_s and yeni_s:
        eski_modlar = set(getattr(eski_s, "KIPLER", {}))
        yeni_modlar = set(getattr(yeni_s, "KIPLER", {}))
        eksik_modlar = sorted(eski_modlar - yeni_modlar)
        if eksik_modlar:
            notlar.append(f"Yeni asistan şu modları desteklemiyor: {', '.join(eksik_modlar)}.")
    return notlar


def baglam_boyutu(gecmis: list[tuple[str, str]], sinir: int = 24000) -> dict:
    """Asistan geçişinde aktarılacak bağlam boyutunu ve kırpılan bölümü hesaplar (C63)."""
    toplam = sum(len(m or "") for _, m in gecmis)
    aktarilan = min(toplam, sinir)
    kirpilan = max(0, toplam - sinir)
    return {"toplam": toplam, "aktarilan": aktarilan, "kirpilan": kirpilan, "kirpildi": kirpilan > 0}


_KURULUM_HATASI = re.compile(r"(?i)not found|bulunamad|winerror 2|no such file|enoent|tanınmıyor|is not recognized")
_OTURUM_HATASI = re.compile(r"(?i)authenticat|not logged in|unauthorized|sign in|login|401|403|oturum")
_KOTA_HATASI = re.compile(r"(?i)quota|rate.?limit|429|limit exceeded|credit|kota|usage limit")
_AG_HATASI = re.compile(r"(?i)timeout|timed out|connection|network|dns|econnrefused|econnreset|unreachable")


def hata_siniflandir(ileti: str, baslik: str = "Asistan", komut: str = "") -> dict:
    """Bağlantı hatasında kurulum, oturum, kota ve ağ sorunlarını ayırır (Y30)."""
    metin = (ileti or "").strip()
    if _KURULUM_HATASI.search(metin):
        return {"tur": "kurulum", "mesaj": f"{baslik} bu bilgisayarda bulunamadı ({komut or baslik}). Kurup PATH'e ekle."}
    if _KOTA_HATASI.search(metin):
        return {"tur": "kota", "mesaj": f"{baslik} kotası doldu veya hız sınırına ulaştı. Başka bir asistanla devam edebilirsin."}
    if _OTURUM_HATASI.search(metin):
        return {"tur": "oturum", "mesaj": f"{baslik} oturumu kapalı. Terminalde {komut or baslik} ile giriş yapıp yeniden dene."}
    if _AG_HATASI.search(metin):
        return {"tur": "ag", "mesaj": f"{baslik} bağlantısı zaman aşımına uğradı veya ağ koptu. İnterneti kontrol edip yeniden dene."}
    return {"tur": "diger", "mesaj": metin or "Bilinmeyen hata."}


def model_kota_grupla(modeller: list[dict]) -> list[dict]:
    """Ortak kotayı/aileyi kullanan modelleri aynı başlıkta gruplar (Y23)."""
    gruplar = defaultdict(list)
    for m in modeller:
        ad = str(m.get("ad") or "")
        kucuk = ad.lower()
        if m.get("grup"):
            grup = str(m["grup"])
        elif "opus" in kucuk:
            grup = "Opus kotası"
        elif "sonnet" in kucuk:
            grup = "Sonnet kotası"
        elif "haiku" in kucuk:
            grup = "Haiku kotası"
        elif kucuk.startswith(("gpt-", "o1", "o3", "o4", "codex")):
            grup = "OpenAI / Codex kotası"
        elif "gemini" in kucuk:
            grup = "Gemini kotası"
        else:
            grup = "Diğer modeller"
        gruplar[grup].append(m)
    return [{"grup": g, "modeller": liste} for g, liste in gruplar.items()]


def kelime_farki(eski: str, yeni: str, bosluk_yoksay: bool = False) -> list[dict]:
    """İki satır arasında kelime düzeyinde fark parçaları üretir (Y66 · C86)."""
    import difflib
    if bosluk_yoksay and " ".join(eski.split()) == " ".join(yeni.split()):
        return [{"tur": "ayni", "metin": yeni}]
    a = re.findall(r"\S+|\s+", eski or "")
    b = re.findall(r"\S+|\s+", yeni or "")
    parcalar = []
    for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            parcalar.append({"tur": "ayni", "metin": "".join(b[b1:b2])})
        elif tag == "delete":
            parcalar.append({"tur": "sil", "metin": "".join(a[a1:a2])})
        elif tag == "insert":
            parcalar.append({"tur": "ekle", "metin": "".join(b[b1:b2])})
        elif tag == "replace":
            parcalar.append({"tur": "sil", "metin": "".join(a[a1:a2])})
            parcalar.append({"tur": "ekle", "metin": "".join(b[b1:b2])})
    return parcalar


def model_ek_turleri(model_ad: str) -> list[str]:
    """Model adına göre desteklenen ek türlerini döndürür (Y29)."""
    kucuk = (model_ad or "").lower()
    if any(k in kucuk for k in ("gemini", "claude", "opus", "sonnet", "haiku", "gpt-4o", "gpt-5", "o3", "o4")):
        return ["metin", "görsel", "PDF"]
    return ["metin"]
