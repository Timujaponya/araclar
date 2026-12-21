"""Yerel asistan bağlantıları. İstemler sadece standart girdiden gönderilir."""
import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path

from cli_yolu import bulunamadi, cli_ortami, cli_yolu, taramayi_yenile
from cli_yolu import calistirici as cli_calistirici

AJANLAR = {"codex": "codex", "claude": "claude", "antigravity": "agy"}


def ozel_klasor(klasor):
    """Kayıt klasörünü hazırlar. Windows'ta mode=0o700 verilmez: Python klasörü yalnız onu oluşturan
    hesaba açar; korumalı ayrı hesapla çalışan bir asistan oluşturursa kullanıcı kendi klasörüne giremez."""
    try:
        if os.name == "nt":
            klasor.mkdir(parents=True, exist_ok=True)
        else:
            klasor.mkdir(parents=True, exist_ok=True, mode=0o700)
        next(klasor.iterdir(), None)
    except OSError as hata:
        raise RuntimeError(f"Kayıt klasörü açılamadı: {klasor}\n"
                           "Klasörün adını değiştirip yeniden dene. Yenisi kendiliğinden oluşturulur.") from hata
    return klasor


def gizli_konsol_var():
    """Bu sürecin Windows'ta gizli bir konsolu var mı? Varsa alt süreçler onu miras alır."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        return bool(hwnd and not ctypes.windll.user32.IsWindowVisible(hwnd))
    except Exception:
        return False


def gizli_konsol_baslat():
    """Windows'ta sıfırdan gizli konsollu süreç açma seçenekleri (pencere göz kırpmaz)."""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return {"startupinfo": si, "creationflags": getattr(subprocess, "CREATE_NEW_CONSOLE", 0)}


def gizli_surec_secenekleri(alt_surec=False):
    """Windows'ta alt süreçlerin (ve onların torunlarının) CMD penceresi açmasını engeller.

    Süreç zaten gizli konsol taşıyorsa creationflags=0 ile o gizli konsol miras alınır; böylece
    agy/codex/claude/npx gibi araçların başlattığı torun süreçler de yeni CMD penceresi açmaz.
    Gizli konsol yoksa alt_surec=True için yeni gizli konsol, diğerleri için CREATE_NO_WINDOW kullanılır.
    """
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    if gizli_konsol_var():
        return {"startupinfo": si, "creationflags": 0}
    bayrak = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if alt_surec else getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return {"startupinfo": si, "creationflags": bayrak}


def kurulum_denetimi():
    """Python, Git, asistan CLI'ları ve WSL'in kurulu olup çalıştığını denetler; hiçbir asistana mesaj
    göndermez. `araclar doktor` ve sohbet penceresi (Ayarlar → Denetim → Kurulum sağlığı) kullanır.
    Her satır: {"ad", "komut", "yol", "bilgi", "durum": "tamam" | "hata" | "bilgi"}."""
    from asistanlar import ADAPTORLER

    taramayi_yenile()
    sonuc = [{"ad": "Python", "komut": "python", "yol": sys.executable, "bilgi": sys.version.split()[0], "durum": "tamam"}]
    komutlar = [("Git", "git")] + [(s.BASLIK, s.KOMUT) for s in ADAPTORLER.values()
                                     if not s.DENEYSEL or cli_yolu(s.KOMUT)]
    if os.name == "nt":
        komutlar.append(("WSL", "wsl.exe"))
    elif os.environ.get("WSL_DISTRO_NAME"):
        sonuc.append({"ad": "WSL", "komut": "", "yol": "", "bilgi": os.environ["WSL_DISTRO_NAME"], "durum": "bilgi"})
    for ad, komut in komutlar:
        asistan = komut not in ("git", "wsl.exe")
        yol = cli_yolu(komut) if asistan else shutil.which(komut)
        satir = {"ad": ad, "komut": komut, "yol": yol or ""}
        if not satir["yol"]:
            sonuc.append({**satir, "bilgi": bulunamadi(komut) if asistan else f"{komut} PATH içinde bulunamadı.", "durum": "hata"})
            continue
        try:
            r = subprocess.run([satir["yol"], "--status" if ad == "WSL" else "--version"],
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=8,
                               env=cli_ortami(yol) if asistan else None,
                               **gizli_surec_secenekleri(alt_surec=True))
            metin = (r.stdout or r.stderr).decode("utf-16-le" if ad == "WSL" and b"\0" in r.stdout else "utf-8", "replace")
            if r.returncode or not metin.strip():
                raise ValueError()
            sonuc.append({**satir, "bilgi": metin.strip().splitlines()[0], "durum": "tamam"})
        except (OSError, subprocess.TimeoutExpired, ValueError):
            sonuc.append({**satir, "bilgi": "Denetim başarısız. Kurulumu kontrol et.", "durum": "hata"})
    return sonuc


def calistirici(ajan):
    return cli_calistirici(AJANLAR[ajan])


class Kanal:
    """Satır bazlı JSON iletişimi. Okuma sırasında iptal ve zaman aşımı desteklenir."""
    def __init__(self, komut, kok, iptal=None, ortam=None):
        self.iptal = iptal
        self.surec = subprocess.Popen(komut, cwd=kok, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                      env=cli_ortami(komut[0], ortam),
                                      **gizli_surec_secenekleri(alt_surec=True))
        self.kuyruk = queue.Queue()
        self.sira = 0
        self.bekleyen = deque()
        self.bildirim = None  # istek() yanıt beklerken gelen bildirimleri isteyen adaptörler için
        threading.Thread(target=self.oku, daemon=True).start()

    def oku(self):
        try:
            for satir in self.surec.stdout:
                self.kuyruk.put(satir)
        finally:
            self.kuyruk.put(None)

    def gonder(self, veri):
        self.surec.stdin.write(json.dumps(veri, ensure_ascii=False) + "\n")
        self.surec.stdin.flush()

    def olay(self):
        return self.bekleyen.popleft() if self.bekleyen else self.satir_oku(180)

    def satir_oku(self, sure):
        son = time.monotonic() + sure
        while time.monotonic() < son:
            if self.iptal and self.iptal.is_set():
                raise InterruptedError("Durduruldu")
            try:
                satir = self.kuyruk.get(timeout=0.15)
            except queue.Empty:
                continue
            if satir is None:
                raise RuntimeError("Bağlantı erken kapandı. İstemcinin oturumunu kontrol et.")
            try:
                veri = json.loads(satir)
            except ValueError:
                continue
            if isinstance(veri, dict):
                return veri
        raise RuntimeError("Yanıt bekleme süresi doldu.")

    def istek(self, yontem, parametre):
        self.sira += 1
        self.gonder({"jsonrpc": "2.0", "id": self.sira, "method": yontem, "params": parametre})
        son = time.monotonic() + 30
        while True:
            olay = self.satir_oku(son - time.monotonic())
            if yontem == "turn/start" and "method" in olay:
                self.bekleyen.append(olay)
                continue
            if "method" in olay or olay.get("id") != self.sira:
                if self.bildirim and "method" in olay and "id" not in olay:
                    self.bildirim(olay)
                continue
            if "error" in olay:
                raise RuntimeError(olay["error"].get("message", "İstek reddedildi."))
            return olay["result"]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        try:
            self.surec.stdin.close()
        except OSError:
            pass
        try:
            self.surec.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.surec.kill()
            self.surec.wait()
        self.surec.stdout.close()


def baslat(kanal):
    kanal.istek("initialize", {"clientInfo": {"name": "araclar", "version": "0.1.0"}})
    kanal.gonder({"method": "initialized", "params": {}})


def codex_akisi(kanal, kok, mesaj, model):
    baslat(kanal)
    ayar = {"cwd": str(kok), "approvalPolicy": "never", "sandbox": "read-only"}
    if model:
        ayar["model"] = model
    kimlik = kanal.istek("thread/start", ayar)["thread"]["id"]
    yield "oturum", kimlik
    kanal.istek("turn/start", {"threadId": kimlik, "input": [{"type": "text", "text": mesaj}]})
    gelen = set()
    while True:
        olay = kanal.olay()
        ad, p = olay.get("method"), olay.get("params", {})
        if p.get("threadId", kimlik) != kimlik:
            continue
        if "id" in olay and ad:
            kanal.gonder({"id": olay["id"], "error": {"code": -32601, "message": "Desteklenmeyen istek"}})
        if ad == "item/agentMessage/delta":
            gelen.add(p.get("itemId"))
            yield "metin", p["delta"]
        elif ad == "item/completed":
            veri = p["item"]
            if veri["type"] == "agentMessage" and veri.get("id") not in gelen:
                yield "metin", veri.get("text", "")
        elif ad == "turn/completed":
            tur = p["turn"]
            if tur["status"] != "completed":
                raise RuntimeError((tur.get("error") or {}).get("message", tur["status"]))
            return


def json_akisi(ajan, kanal):
    metin_var = False
    while True:
        olay = kanal.olay()
        if ajan == "claude":
            tur = olay.get("type")
            if tur == "system" and olay.get("session_id"):
                yield "oturum", olay["session_id"]
            elif tur == "stream_event":
                fark = olay["event"].get("delta", {})
                if fark.get("type") == "text_delta":
                    metin_var = True
                    yield "metin", fark["text"]
            elif tur == "result":
                if olay.get("is_error"):
                    raise RuntimeError(olay.get("result") or "Claude isteği tamamlayamadı.")
                if not metin_var:
                    yield "metin", olay.get("result", "")
                return
        elif olay.get("event") == "step_update":
            adim = olay["step_update"]
            if adim.get("conversation_id"):
                yield "oturum", adim["conversation_id"]
            if adim.get("step_type") == "agent_response" and adim.get("text_delta"):
                metin_var = True
                yield "metin", adim["text_delta"]
        elif olay.get("event") == "result":
            sonuc = olay["result"]
            if sonuc.get("conversation_id"):
                yield "oturum", sonuc["conversation_id"]
            if sonuc.get("status") != "SUCCESS":
                raise RuntimeError(sonuc.get("error") or "Antigravity isteği tamamlayamadı.")
            if not metin_var:
                yield "metin", sonuc.get("response", "")
            return


def akis(ajan, kok, mesaj, model=None, iptal=None):
    komut = [calistirici(ajan)]
    if ajan == "codex":
        with Kanal(komut + ["app-server"], kok, iptal) as kanal:
            yield from codex_akisi(kanal, kok, mesaj, model)
        return
    if ajan == "claude":
        komut += ["-p", "--verbose", "--include-partial-messages", "--tools", "", "--strict-mcp-config"]
    else:
        komut += ["--input-format", "stream-json", "--sandbox"]
    komut += ["--output-format", "stream-json"]
    if model:
        komut += ["--model", model]
    with Kanal(komut, kok, iptal) as kanal:
        if ajan == "claude":
            kanal.surec.stdin.write(mesaj)
            kanal.surec.stdin.close()
        else:
            kanal.gonder({"event": "user", "message": {"content": mesaj}})
        yield from json_akisi(ajan, kanal)


def durum(ajan, kok, bildir=print):
    yol = calistirici(ajan)
    def al(*args):
        r = subprocess.run([yol, *args], cwd=kok, env=cli_ortami(yol), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=25,
                           **gizli_surec_secenekleri(alt_surec=True))
        if r.returncode:
            raise RuntimeError("Bilgi alınamadı. İstemci oturumunu kontrol et.")
        return r.stdout
    if ajan == "codex":
        with Kanal([yol, "app-server"], kok) as k:
            baslat(k)
            hesap = k.istek("account/read", {"refreshToken": False}).get("account")
            bildir("Oturum:", (hesap or {}).get("type", "kapalı"))
            liste = k.istek("model/list", {})
            modeller = [m["id"] for m in liste["data"]]
            bildir("Model kataloğu:", ", ".join(modeller))
            limit = k.istek("account/rateLimits/read", {})["rateLimits"]
            for ad in ("primary", "secondary"):
                pencere = limit.get(ad)
                if pencere:
                    dk = pencere.get("windowDurationMins")
                    sure = {300: "5 saat", 10080: "Haftalık"}.get(dk, f"{dk} dk")
                    from datetime import datetime
                    zaman = pencere.get("resetsAt")
                    ek = datetime.fromtimestamp(zaman).strftime(" · %d.%m %H:%M") if zaman else ""
                    bildir(f"{sure} · kalan %{100-pencere['usedPercent']}{ek}")
            return modeller
    elif ajan == "claude":
        hesap = json.loads(al("auth", "status", "--json"))
        bildir("Oturum:", "açık" if hesap.get("loggedIn") else "kapalı")
        bildir("Model ve kota için Claude Code içinde /model ve /usage kullan.")
        return []
    else:
        ham = al("models").strip()
        bildir(ham)
        for satir in json.loads(al("usage", "--json"))["response"].splitlines():
            if "%" in satir and "@" not in satir:
                bildir(satir)
        return [r.split("\t")[0] for r in ham.splitlines() if "\t" in r]


def sohbet(ajan, kok, mesaj, model, klasor):
    ozel_klasor(klasor)
    yol = klasor / (uuid.uuid4().hex + ".jsonl")
    print("Yerel kayıt:", yol, file=sys.stderr)
    with yol.open("x", encoding="utf-8", buffering=1) as f:
        def yaz(tur, veri):
            f.write(json.dumps({"tur": tur, "veri": veri}, ensure_ascii=False) + "\n")
        yaz("istek", dict(ajan=ajan, proje=str(kok), model=model, mesaj=mesaj))
        oturum = None
        try:
            for tur, veri in akis(ajan, kok, mesaj, model):
                if tur == "oturum":
                    if veri == oturum:
                        continue
                    oturum = veri
                yaz(tur, veri)
                if tur == "metin":
                    print(veri, end="", flush=True)
        except BaseException:
            yaz("durum", "yarım")
            raise
        yaz("durum", "tamam")
        print()


def main(args):
    p = argparse.ArgumentParser(prog="araclar baglanti")
    p.add_argument("ajan", choices=AJANLAR, nargs="?")
    p.add_argument("--sohbet", action="store_true", help="tek mesaj gönder, yanıtı canlı göster")
    p.add_argument("--model")
    p.add_argument("--proje", type=Path, default=Path.cwd())
    a = p.parse_args(args)
    if a.sohbet and not a.ajan:
        p.error("Sohbet için asistan seç.")
    kok = a.proje.resolve()
    if not kok.is_dir():
        p.error("Proje klasörü bulunamadı.")
    kod = 0
    for ajan in ([a.ajan] if a.ajan else AJANLAR):
        print(f"\n{ajan} · {kok}", flush=True)
        try:
            if a.sohbet:
                print("İstemcinin hesap ayarları ve ücretleri geçerlidir. Mesaj ve yanıt yerelde saklanır.")
                mesaj = input("Mesaj (boş bırakırsan iptal) > ").strip()
                if mesaj:
                    sohbet(ajan, kok, mesaj, a.model, Path.home()/".config"/"araclar"/"sohbetler")
            else:
                durum(ajan, kok)
        except KeyboardInterrupt:
            print("\nDurduruldu.", file=sys.stderr)
            return 130
        except (RuntimeError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as hata:
            print(f"\n{ajan}: {hata}", file=sys.stderr)
            kod = 1
    return kod
