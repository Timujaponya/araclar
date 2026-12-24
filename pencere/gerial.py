"""Bir turda değişen dosyaları bulma ve geri alma (git depolarında). Yalnızca standart kütüphane.

Görüntü yalnızca commit'ten farklı dosyaları saklar: {"head": ..., "dosyalar": {yol: blob | None | "?"}}.
None silinmiş, "?" saklanmayan (gizli, çok büyük ya da bağlantı) dosyadır. İçerik git nesnesi olarak
bayt bayt durur; index'e, dallara ve stash'e dokunulmaz."""
import os
import subprocess
import tempfile
from pathlib import Path

from pano import cekirdek

EN_BUYUK = 5 * 1024 * 1024


def _git(kok, *args, girdi=None, crlf="input"):
    ayar = ["-c", f"core.autocrlf={crlf}"] if os.name != "nt" and str(kok).startswith("/mnt/") else []
    r = subprocess.run(["git", "-C", str(kok), *ayar, *args], input=girdi, capture_output=True, timeout=60,
                       env={**os.environ, **cekirdek.git_ortami(Path(kok)), "GIT_OPTIONAL_LOCKS": "0"}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip() or "git çalışmadı")
    return r.stdout


def gizli_mi(yol):
    ad = Path(yol).name.lower()
    return ad.startswith(".env") or ad.endswith((".key", ".pem", ".pfx"))


def _tepe(kok):
    return Path(_git(kok, "rev-parse", "--show-toplevel").decode("utf-8").strip())


def goruntu(kok):
    """Çalışma klasörünün durumu; git deposu değilse ya da okunamıyorsa None."""
    try:
        tepe, head = _git(kok, "rev-parse", "--show-toplevel", "HEAD").decode("utf-8").splitlines()
        tepe = Path(tepe)
        ham = _git(tepe, "status", "--porcelain=v1", "-z", "-uall", "--no-renames").decode("utf-8", "surrogateescape")
        dosyalar, oku = {}, []
        for kayit in filter(None, ham.split("\0")):
            yol = kayit[3:]
            tam = tepe / yol
            if not os.path.lexists(tam):
                dosyalar[yol] = None
            elif gizli_mi(yol) or "\n" in yol or tam.is_symlink() or not tam.is_file() or tam.stat().st_size > EN_BUYUK:
                dosyalar[yol] = "?"
            else:
                oku.append(yol)
        if oku:
            bloblar = _git(tepe, "hash-object", "-w", "--no-filters", "--stdin-paths",
                           girdi="".join(y + "\n" for y in oku).encode("utf-8", "surrogateescape")).decode().split()
            dosyalar.update(zip(oku, bloblar))
        return {"head": head, "dosyalar": dosyalar}
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
        return None


def degisenler(kok, once, sonra):
    """(değişen yollar, geri alınabilir mi)"""
    if not once or not sonra:
        return [], False
    a, b = once["dosyalar"], sonra["dosyalar"]
    yollar = {y for y in a.keys() | b.keys() if a.get(y, "") != b.get(y, "")}
    if once["head"] != sonra["head"]:
        try:
            fark = _git(_tepe(kok), "diff", "--name-only", "-z", once["head"], sonra["head"])
            yollar |= set(filter(None, fark.decode("utf-8", "surrogateescape").split("\0")))
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            pass
        return sorted(yollar), False  # commit atılmış; geçmişe dokunulmaz
    return sorted(yollar), bool(yollar) and not any("?" in (a.get(y), b.get(y)) for y in yollar)


def zincir(turlar):
    """Art arda turların (once, sonra) görüntülerini tek bir (once, sonra) çiftine indirir. Turların arasında
    elle değişmiş dosya varsa ValueError; o dosyanın hangi hale döneceği belirsizdir."""
    ilk, son = {}, {}
    head = turlar[0][0]["head"]
    for once, sonra in turlar:
        if once["head"] != head or sonra["head"] != head:
            raise ValueError("Arada commit atılmış. Dosyalara dokunulmadı.")
        a, b = once["dosyalar"], sonra["dosyalar"]
        for yol in {y for y in a.keys() | b.keys() if a.get(y, "") != b.get(y, "")}:
            if yol in son and son[yol] != a.get(yol, ""):
                raise ValueError(f"{yol} yanıtların arasında elle değişmiş. Dosyalara dokunulmadı.")
            ilk.setdefault(yol, a.get(yol, ""))
            son[yol] = b.get(yol, "")
    return tuple({"head": head, "dosyalar": {y: d for y, d in g.items() if d != ""}} for g in (ilk, son))


def sonradan_degisen_satirlar(kok, sonra, dosyalar=None):
    """Geri almadan önce turdan sonra elle düzenlenen satır numaralarını işaretler (Y67)."""
    import difflib
    tepe = _tepe(kok)
    hedefler = list(dosyalar) if dosyalar is not None else list(sonra.get("dosyalar", {}))
    sonuc = {}
    for yol in hedefler:
        blob = sonra.get("dosyalar", {}).get(yol)
        tam = tepe / yol
        try:
            eski = b"" if blob in (None, "?") else _git(tepe, "cat-file", "blob", blob)
            yeni = tam.read_bytes() if tam.is_file() else b""
        except (OSError, RuntimeError):
            continue
        if eski == yeni:
            continue
        a = eski.decode("utf-8", "replace").splitlines()
        b = yeni.decode("utf-8", "replace").splitlines()
        satirlar = []
        for tag, _a1, _a2, b1, b2 in difflib.SequenceMatcher(None, a, b).get_opcodes():
            if tag != "equal":
                satirlar.extend(range(b1 + 1, max(b1 + 1, b2) + 1))
        if satirlar:
            sonuc[yol] = satirlar[:200]
    return sonuc


def geri_al(kok, once, sonra, secilen=None):
    """Turdan önceki içeriği geri yazar. secilen verilirse yalnızca seçili dosyaları geri alır (Y68)."""
    yollar, olur = degisenler(kok, once, sonra)
    if not olur:
        raise ValueError("Bu değişiklik buradan geri alınamaz.")
    if secilen is not None:
        sec_set = set(secilen)
        yollar = [y for y in yollar if y in sec_set]
        if not yollar:
            raise ValueError("Geri alınacak geçerli dosya seçilmedi.")
    simdi = goruntu(kok)
    if not simdi or simdi["head"] != sonra["head"]:
        raise ValueError("Bu arada commit atılmış ya da dal değişmiş. Dosyalara dokunulmadı.")
    farkli = [y for y in yollar if simdi["dosyalar"].get(y, "") != sonra["dosyalar"].get(y, "")]
    if farkli:
        raise ValueError("Sonradan değişen dosya var, hiçbirine dokunulmadı: " + ", ".join(farkli[:5]))
    tepe = _tepe(kok)
    yeni = {}
    for yol in yollar:  # yazmadan önce bütün içerikleri hazırla
        if not (tepe / yol).parent.resolve().is_relative_to(tepe.resolve()):
            raise ValueError(f"{yol} proje dışına çıkıyor. Dosyalara dokunulmadı.")
        if yol in once["dosyalar"]:
            blob = once["dosyalar"][yol]
            yeni[yol] = None if blob is None else _git(tepe, "cat-file", "blob", blob)
        elif _git(tepe, "ls-tree", "-z", "HEAD", "--", yol):
            simdiki = (tepe / yol).read_bytes() if (tepe / yol).is_file() else None
            crlf = simdiki is not None and b"\r\n" in simdiki  # WSL'de Windows checkout'u
            icerik = _git(tepe, "cat-file", "--filters", f"HEAD:{yol}", crlf="true" if crlf else "input")
            if simdiki is not None and not crlf:  # dosya LF ise autocrlf yüzünden CRLF'ye dönmesin
                ham = _git(tepe, "cat-file", "blob", f"HEAD:{yol}")
                icerik = ham if icerik.replace(b"\r\n", b"\n") == ham else icerik
            yeni[yol] = icerik
        else:
            yeni[yol] = None  # bu turda oluşmuş
    for yol, icerik in yeni.items():
        tam = tepe / yol
        if icerik is None:
            tam.unlink(missing_ok=True)
            ust = tam.parent
            while ust != tepe and ust.is_dir() and not any(ust.iterdir()):
                ust.rmdir()
                ust = ust.parent
            continue
        tam.parent.mkdir(parents=True, exist_ok=True)
        kip = tam.stat().st_mode & 0o777 if tam.exists() else 0o644
        fd, gecici = tempfile.mkstemp(dir=tam.parent)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(icerik)
            os.chmod(gecici, kip)
            os.replace(gecici, tam)
        finally:
            Path(gecici).unlink(missing_ok=True)
    return yollar


KESINTI_SAKLA = 10  # depo başına tutulan son kesinti yedeği


def kesinti_koru(kok, etiket="kesinti"):
    """Kota veya hata kesintisinde çalışma dosyalarını ayrı bir Git referansında korur (C18).
    Gerçek index, dal ve çalışma klasörü değiştirilmez."""
    import re
    import time

    tepe = _tepe(kok)
    head = _git(tepe, "rev-parse", "--verify", "HEAD").decode().strip()
    durum = _git(tepe, "status", "--porcelain", "-uall")
    if not durum.strip():
        return None
    temiz_etiket = re.sub(r"[^a-zA-Z0-9._-]", "-", str(etiket or "kesinti"))[:40]
    ref = f"refs/araclar/kesinti/{temiz_etiket}-{int(time.time())}"
    with tempfile.TemporaryDirectory(prefix="araclar-idx-") as tmp:
        idx = Path(tmp) / "index"
        env = {**os.environ, **cekirdek.git_ortami(tepe), "GIT_INDEX_FILE": str(idx), "GIT_OPTIONAL_LOCKS": "0"}
        def git_idx(*args):
            r = subprocess.run(["git", "-C", str(tepe), *args], capture_output=True, timeout=60, env=env,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode:
                raise RuntimeError(r.stderr.decode("utf-8", "replace").strip() or "git index hatası")
            return r.stdout
        git_idx("read-tree", head)
        git_idx("add", "-A")
        agac = git_idx("write-tree").decode().strip()
        commit = git_idx("commit-tree", agac, "-p", head, "-m", f"araclar kesinti koruması: {temiz_etiket}").decode().strip()
        _git(tepe, "update-ref", ref, commit)
    for eski in sorted(kesinti_listele(kok), key=lambda r: int(r["ref"].rpartition("-")[2]))[:-KESINTI_SAKLA]:
        _git(tepe, "update-ref", "-d", eski["ref"])
    return {"ref": ref, "commit": commit}


def kesinti_listele(kok):
    """Korunmuş kesinti referanslarını listeler (C18)."""
    tepe = _tepe(kok)
    cikti = _git(tepe, "for-each-ref", "--format=%(refname) %(objectname:short)", "refs/araclar/kesinti").decode("utf-8", "replace")
    return [{"ref": s.split()[0], "commit": s.split()[1]} for s in cikti.splitlines() if len(s.split()) >= 2]
