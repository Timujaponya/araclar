"""Çok yüksek zorluk grubu bileşenleri: oturum oynatma, iş bölme, çok depolu kart, mutasyon sınama,
içeriksiz onay bildirimi ve yerel panel eklentileri (C20, C22, C40, C58, C78, C96)."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request

from devir import devir as devir_araci


# --- C20: Oturumu yeniden oynatma ---
def oturum_oynatma_kaydi(db, sohbet_no: int) -> dict:
    """Sohbetin tüm turlarını ve onay/dosya olaylarını adım adım oynatılabilir zaman çizelgesine çevirir (C20)."""
    s = db.execute("SELECT id, yol, baslik, ajan, mod FROM sohbet WHERE id=?", (sohbet_no,)).fetchone()
    if not s:
        raise ValueError("Sohbet bulunamadı.")
    adimlar = []
    for i, t in enumerate(db.execute("SELECT * FROM tur WHERE sohbet=? ORDER BY id", (sohbet_no,)), 1):
        adimlar.append({"adim": len(adimlar) + 1, "tur": "kullanici", "tur_no": i, "metin": t["mesaj"]})
        ogeler = json.loads(t["ogeler"] or "[]")
        for o in ogeler:
            adimlar.append({"adim": len(adimlar) + 1, "tur": o.get("tur", "metin"), "tur_no": i,
                            "ajan": t["ajan"], "oge": o})
        adimlar.append({"adim": len(adimlar) + 1, "tur": "tur_sonu", "tur_no": i, "ajan": t["ajan"],
                        "durum": t["durum"], "sure": t["sure"]})
    return {"sohbet": dict(s), "adim_sayisi": len(adimlar), "adimlar": adimlar}


# --- C22: İşi bölme ---
def isi_bol(gorev: str, dosyalar: list[str], parca_sayisi: int = 2) -> list[dict]:
    """İşi ve dosya alanlarını örtüşmeyen alt parçalara böler (C22)."""
    gruplar = defaultdict(list)
    for d in sorted(set(dosyalar)):
        parca = str(d).replace("\\", "/").split("/")[0] if "/" in str(d).replace("\\", "/") else "(kök)"
        gruplar[parca].append(str(d).replace("\\", "/"))
    hedef_sayi = max(1, min(int(parca_sayisi), max(1, len(gruplar))))
    kovalar = [{"parca": i + 1, "gorev": f"{gorev} (parça {i + 1}/{hedef_sayi})", "alan": [], "dosyalar": []}
               for i in range(hedef_sayi)]
    for kok, liste in sorted(gruplar.items(), key=lambda x: -len(x[1])):
        en_az = min(kovalar, key=lambda k: len(k["dosyalar"]))
        en_az["dosyalar"].extend(liste)
        en_az["alan"].append(f"{kok}/**" if kok != "(kök)" else "*")
    return [k for k in kovalar if k["dosyalar"]] or kovalar[:1]


# --- C40: Çok depolu kart ---
def cok_depolu_kart_olustur(depo_yollari: list[Path], gorev: str, ajan: str, kayit_dosyasi: Path) -> dict:
    """Birden fazla Git deposunu tek koordineli kart altında izler (C40)."""
    depolar = []
    for yol in depo_yollari:
        p = Path(yol).resolve()
        bilgi = devir_araci.git_bilgisi(p)
        depolar.append({"ad": p.name, "yol": str(p), "dal": bilgi.get("dal", ""),
                        "head": bilgi.get("commit", ""), "degisen": bilgi.get("degisen_sayisi", 0)})
    kart = {"gorev": gorev, "ajan": ajan, "durum": "aktif", "zaman": int(time.time()), "depolar": depolar}
    kayit_dosyasi = Path(kayit_dosyasi)
    kayit_dosyasi.parent.mkdir(parents=True, exist_ok=True)
    kayit_dosyasi.write_text(json.dumps(kart, ensure_ascii=False, indent=2), encoding="utf-8")
    return kart


def cok_depolu_durum(kayit_dosyasi: Path) -> dict:
    veri = json.loads(Path(kayit_dosyasi).read_text("utf-8"))
    for d in veri.get("depolar", []):
        p = Path(d["yol"])
        if p.is_dir():
            bilgi = devir_araci.git_bilgisi(p)
            d["dal"] = bilgi.get("dal", d.get("dal", ""))
            d["head"] = bilgi.get("commit", d.get("head", ""))
            d["degisen"] = bilgi.get("degisen_sayisi", 0)
    return veri


# --- C58: Telefona içeriksiz onay bildirimi ---
def iceriksiz_onay_paketi(sohbet_no: int, izin_no: str, izin_turu: str, risk: str = "orta") -> dict:
    """Kod, dosya yolu ve sır içermeyen salt onay bildirim paketi üretir (C58)."""
    return {
        "olay": "onay_gerekiyor",
        "sohbet_no": int(sohbet_no),
        "izin_no": str(izin_no)[:32],
        "tur": str(izin_turu)[:20],
        "risk": risk if risk in ("dusuk", "orta", "yuksek") else "orta",
        "zaman": int(time.time()),
    }


def onay_bildirimi_gonder(webhook_url: str, paket: dict, zaman_asimi: int = 5) -> dict:
    """İçeriksiz onay paketini HTTPS webhook'a gönderir (C58)."""
    if not str(webhook_url).startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise ValueError("Bildirim adresi https:// veya localhost olmalı.")
    govde = json.dumps(paket, ensure_ascii=False).encode("utf-8")
    istek = urllib.request.Request(webhook_url, data=govde, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
        return {"durum": yanit.status, "gonderildi": 200 <= yanit.status < 300}


# --- C78: Testin hatayı yakaladığını sınama (mutasyon testi) ---
_MUTASYONLAR = (
    (r"==", "!=", "eşitlik terslendi"),
    (r">=", "<", "büyük-eşit terslendi"),
    (r"\bTrue\b", "False", "True → False"),
    (r"\bFalse\b", "True", "False → True"),
)


def mutasyon_sina(kaynak_dosya: Path, test_komutu, kok: Path, en_cok: int = 5, satirlar=None, dur=lambda: False,
                  calistir=None, sure: int = 300) -> dict:
    """Geçici kopyada küçük hatalar yapıp testin bunları yakaladığını sınar (C78). Projenin kendisi değişmez.

    satirlar verilirse yalnızca bu satırlar bozulur. calistir(komut, klasör, süre) -> (çıkış kodu | None, çıktı, saniye)."""
    if calistir is None:
        def calistir(komut, klasor, en_uzun):
            r = subprocess.run(komut, cwd=str(klasor), capture_output=True, timeout=en_uzun, stdin=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.returncode, r.stdout.decode("utf-8", "replace"), 0
    kok = Path(kok).resolve()
    goreli = Path(kaynak_dosya).resolve().relative_to(kok)
    metin = (kok / goreli).read_bytes().decode("utf-8")
    yorum = ("#", "//", "*", "/*")

    adaylar = []
    for desen, yeni, aciklama in _MUTASYONLAR:
        for m in re.finditer(desen, metin):
            no = metin.count("\n", 0, m.start()) + 1
            satir = metin[metin.rfind("\n", 0, m.start()) + 1:].split("\n", 1)[0].strip()
            if (satirlar is None or no in satirlar) and not satir.startswith(yorum):
                adaylar.append((m.start(), m.end(), yeni, aciklama, no, satir))
    adaylar = sorted(adaylar)[:: max(1, len(adaylar) // en_cok)][:en_cok]  # dosyaya yayılsın
    if not adaylar:
        return {"toplam": 0, "yakalanan": 0, "kacan": 0, "oran": 0.0, "sonuclar": []}

    sonuclar = []
    with tempfile.TemporaryDirectory(prefix="araclar-mut-", ignore_cleanup_errors=True) as tmp:
        kopya_kok = Path(tmp) / "depo"
        shutil.copytree(kok, kopya_kok, ignore=shutil.ignore_patterns(".git", "__pycache__", "venv", ".venv", "node_modules"),
                        ignore_dangling_symlinks=True)
        hedef = kopya_kok / goreli
        kod, cikti, _ = calistir(test_komutu, kopya_kok, sure)
        if kod != 0:
            raise RuntimeError("Testler geçici kopyada değişiklik yapılmadan da geçmedi, sınama yapılamadı. "
                               "Kopyada .git, sanal ortam ve node_modules bulunmaz.\n" + (cikti or "")[-500:])
        for i, (bas, son, yeni, aciklama, no, satir) in enumerate(adaylar, 1):
            if dur():
                break
            hedef.write_bytes((metin[:bas] + yeni + metin[son:]).encode("utf-8"))
            shutil.rmtree(hedef.parent / "__pycache__", ignore_errors=True)  # aynı boyuttaki değişiklikte eski derleme kullanılmasın
            kod = calistir(test_komutu, kopya_kok, sure)[0]
            sonuclar.append({"no": i, "mutasyon": aciklama, "satir": no, "metin": satir[:120], "yakalandi": kod != 0})
    yakalanan = sum(s["yakalandi"] for s in sonuclar)
    return {"toplam": len(sonuclar), "yakalanan": yakalanan, "kacan": len(sonuclar) - yakalanan,
            "oran": round(yakalanan / len(sonuclar) * 100, 1) if sonuclar else 0.0, "sonuclar": sonuclar}


# --- C96: Yerel panel eklentileri ---
IZINLI_EKLENTI_YETKILERI = {"okuma", "sohbet_ozeti", "proje_bilgi"}


def panel_eklentilerini_yukle(eklenti_dizini: Path) -> list[dict]:
    """Yerel panel eklentilerini manifest doğrulamasıyla listeler (C96)."""
    dizin = Path(eklenti_dizini)
    if not dizin.is_dir():
        return []
    eklentiler = []
    for manifest_yolu in sorted(dizin.glob("*/eklenti.json")):
        try:
            veri = json.loads(manifest_yolu.read_text("utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        eid = str(veri.get("id") or "").strip()
        baslik = str(veri.get("baslik") or "").strip()
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,39}", eid) or not baslik:
            continue
        izinler = [x for x in (veri.get("izinler") or []) if x in IZINLI_EKLENTI_YETKILERI]
        eklentiler.append({
            "id": eid,
            "baslik": baslik,
            "surum": str(veri.get("surum") or "0.1.0"),
            "aciklama": str(veri.get("aciklama") or ""),
            "izinler": izinler,
            "klasor": str(manifest_yolu.parent),
            "betik": (manifest_yolu.parent / "panel.js").is_file(),
        })
    return eklentiler
