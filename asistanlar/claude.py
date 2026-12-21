"""Claude Code adaptörü: satır satır JSON akışı (2.1.335 ile denendi)."""
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

from .temel import (RET, RISKLI_KOMUTLAR, BEKLEME, DisSohbet, Izin, Kota, KotaBitti, Oge, Oturum, Secenek, altinda,
                    yerine_koy, gorsel_oku)

UC = 256 << 10  # listelerken dosyanın başından ve sonundan okunan bayt


def ayar_klasoru():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def _satirlar(yol, bas=None):
    """JSON satırları. bas verilirse yalnızca dosyanın başı ve sonu okunur."""
    with open(yol, "rb") as f:
        if bas is None:
            parcalar = [f.read()]
        else:
            ilk = f.read(bas)
            f.seek(0, os.SEEK_END)
            boy = f.tell()
            parcalar = [ilk]
            if boy > bas:
                f.seek(max(bas, boy - bas))
                parcalar.append(f.read().partition(b"\n")[2])  # yarım satırı at
    for parca in parcalar:
        for satir in parca.splitlines():
            try:
                veri = json.loads(satir)
            except ValueError:
                continue
            if isinstance(veri, dict):
                yield veri


def _kullanici_metni(olay):
    """Kullanıcının yazdığı metin; araç sonucu, iç not ya da komut çıktısıysa None."""
    if olay.get("isMeta") or olay.get("isSidechain") or olay.get("isCompactSummary"):
        return None
    icerik = (olay.get("message") or {}).get("content")
    if isinstance(icerik, list):
        if any(isinstance(o, dict) and o.get("type") == "tool_result" for o in icerik):
            return None
        icerik = "\n".join(o.get("text", "") for o in icerik if isinstance(o, dict) and o.get("type") == "text")
    if not isinstance(icerik, str) or not icerik.strip():
        return None
    if icerik.lstrip().startswith(("<local-command-", "<system-reminder>", "[Request interrupted")):
        return None
    return icerik


def _arac_ozeti(ad, girdi):
    g = girdi if isinstance(girdi, dict) else {}
    yol = g.get("file_path") or g.get("path") or ""
    dosya = Path(yol).name if yol else ""
    if ad == "Read" and dosya:
        return f"Okunuyor: {dosya}"
    if ad in ("Edit", "MultiEdit", "NotebookEdit") and dosya:
        return f"Düzenleniyor: {dosya}"
    if ad == "Write" and dosya:
        return f"Yazılıyor: {dosya}"
    if ad in ("Bash", "PowerShell"):
        acik = (g.get("description") or g.get("command") or ad).strip().splitlines()[0]
        return acik[:72]
    if ad == "Grep":
        return f"Aranıyor: {str(g.get('pattern') or '')[:48]}".strip(": ")
    if ad == "Glob":
        return f"Dosyalar taranıyor: {str(g.get('pattern') or '')[:48]}".strip(": ")
    if ad in ("Agent", "Task") and g.get("description"):
        return f"Alt ajan: {str(g['description'])[:60]}"
    if ad in ("WebSearch", "WebFetch"):
        return f"Web: {str(g.get('query') or g.get('url') or '')[:56]}".strip(": ")
    return ad or "Araç"


class ClaudeOturumu(Oturum):
    BASLIK = "Claude Code"
    KISA, RENK, SIRA = "Claude", "#b4532f", 10
    KOMUT = "claude"
    GORSEL = True
    YAZMAYI_DENETLE = True
    DENENEN = "2.1.335"
    SECENEKLER = {"efor": Secenek("Düşünme düzeyi", ("low", "medium", "high", "xhigh", "max"))}
    KIPLER = {"planla": "plan", "sor": "manual", "duzenle": "acceptEdits", "otomatik": "auto"}
    KANALSIZ = ("kota",)
    KOTA_ARALIGI = 300  # Claude kotayı yalnızca bir yanıtta bildirir; arada hesap uç noktasından okunur
    KOTA_ADRESI = "https://api.anthropic.com/api/oauth/usage"

    @classmethod
    def gecmis_listesi(cls):
        sonuc = []
        for yol in (ayar_klasoru() / "projects").glob("*/*.jsonl"):
            try:
                zaman = yol.stat().st_mtime
                baslik = ilk = klasor = ""
                for olay in _satirlar(yol, UC):
                    tur = olay.get("type")
                    if tur == "custom-title" and olay.get("customTitle"):
                        baslik = olay["customTitle"]
                    elif tur in ("ai-title", "summary") and not baslik:
                        baslik = olay.get("aiTitle") or olay.get("summary") or ""
                    elif tur == "user":
                        klasor = klasor or olay.get("cwd") or ""
                        if not ilk:
                            ilk = _kullanici_metni(olay) or ""
            except OSError:
                continue
            if ilk:
                sonuc.append(DisSohbet(yol.stem, " ".join((baslik or ilk).split())[:120], klasor, zaman,
                                       " ".join(ilk.split())[:300], str(yol)))
        return sonuc

    @classmethod
    def gecmis_oku(cls, kimlik):
        if not re.fullmatch(r"[\w-]{8,80}", kimlik or ""):
            raise ValueError("Claude oturum kimliği geçersiz.")
        yol = next((ayar_klasoru() / "projects").glob(f"*/{kimlik}.jsonl"), None)
        if yol is None:
            raise ValueError("Claude sohbeti bulunamadı.")
        turlar = []
        for olay in _satirlar(yol):
            if olay.get("type") == "user" and (metin := _kullanici_metni(olay)) is not None:
                turlar.append([metin, ""])
            elif olay.get("type") == "assistant" and turlar and not olay.get("isSidechain"):
                parca = "".join(o.get("text", "") for o in (olay.get("message") or {}).get("content") or []
                                if isinstance(o, dict) and o.get("type") == "text")
                if parca:
                    turlar[-1][1] += ("\n\n" if turlar[-1][1] else "") + parca
        return [tuple(t) for t in turlar]

    def kurallar(self):
        """Sor kuralları kullanıcının kendi izin listesinden önce gelir."""
        hep = [f"mcp__{ad}" for ad in self.mcp] + ["Edit", "Write", "NotebookEdit"]
        if self.mod == "otomatik":
            return hep + [f"{kabuk}({k} *)" for kabuk in ("Bash", "PowerShell") for k in RISKLI_KOMUTLAR]
        return hep + ["Bash", "PowerShell"]

    def baslat(self):
        arglar = ["-p", "--input-format", "stream-json", "--output-format", "stream-json",
                  "--verbose", "--include-partial-messages", "--permission-prompts", "host",
                  "--permission-prompt-tool", "stdio", "--permission-mode", self.KIPLER[self.mod],
                  "--disallowedTools", "AskUserQuestion",
                  "--settings", json.dumps({"permissions": {"ask": self.kurallar()}})]
        if self.mcp:
            arglar += ["--mcp-config", json.dumps({"mcpServers": {
                ad: {"type": "http", "url": url} for ad, url in self.mcp.items()}})]
        if self.secenekler.get("efor"):
            arglar += ["--effort", self.secenekler["efor"]]
        if self.model:
            arglar += ["--model", self.model]
        if self.kimlik:
            arglar += ["--resume", self.kimlik]
        elif self.ad:  # Claude Code'un kendi sohbet listesinde (/resume) bu adla görünür
            arglar += ["--name", self.ad]
        self.onceki_usd = None if self.kimlik else 0
        self.kanal = self.kanal_ac(*arglar)
        self.bilgi = self.denetim("initialize")

    def denetim(self, tur):
        no = uuid.uuid4().hex
        self.yaz({"type": "control_request", "request_id": no, "request": {"subtype": tur}})
        while True:
            yanit = self.kanal.satir_oku(60).get("response") or {}
            if yanit.get("request_id") == no:
                if yanit.get("subtype") != "success":
                    raise RuntimeError(yanit.get("error") or "Claude isteği tamamlayamadı.")
                return yanit.get("response") or {}

    def skiller(self):
        return [Oge(k["name"], aciklama=k.get("description", "")) for k in self.bilgi.get("commands", [])]

    def modeller(self):
        return [Oge(m["value"], m.get("displayName", ""), m.get("description", "")) for m in self.bilgi.get("models", [])]

    def mcpler(self):
        return [Oge(m["name"], durum=m.get("status", "")) for m in self.denetim("mcp_status").get("mcpServers", [])]

    def tur(self, mesaj):
        icerik = mesaj
        if self.gorseller:
            icerik = [{"type": "text", "text": mesaj}] + [
                {"type": "image", "source": {"type": "base64", "media_type": tur, "data": veri}}
                for tur, veri in map(gorsel_oku, self.gorseller)]
        self.yaz({"type": "user", "message": {"role": "user", "content": icerik}})
        akti = doldu = False
        olcumler = {}
        while True:
            olay = self.kanal.satir_oku(BEKLEME)
            tur = olay.get("type")
            if tur == "system" and olay.get("session_id"):
                self.kimlik = olay["session_id"]
                self.gercek_model = olay.get("model") or self.model
            elif tur == "stream_event" and not olay.get("parent_tool_use_id"):
                fark = olay["event"].get("delta", {})
                if fark.get("type") == "text_delta":
                    akti = True
                    yield "metin", fark["text"]
            elif tur in ("assistant", "user"):
                m = olay.get("message") or {}
                if tur == "assistant" and m.get("id") and m.get("usage"):
                    olcumler[m["id"]] = m["usage"]
                for oge in m.get("content") or []:
                    if not isinstance(oge, dict):
                        continue
                    if oge.get("type") == "tool_use":
                        ad_arac = oge.get("name") or ""
                        girdi = oge.get("input") or {}
                        if ad_arac == "TodoWrite" and isinstance(girdi.get("todos"), list):
                            liste = [{"baslik": str(x.get("content") or x.get("activeForm") or "").strip()[:120],
                                      "durum": {"completed": "tamam", "in_progress": "aktif"}.get(x.get("status"), "bekliyor")}
                                     for x in girdi["todos"] if isinstance(x, dict) and (x.get("content") or x.get("activeForm"))]
                            if liste:
                                yield "adim_liste", liste
                        elif ad_arac not in ("ExitPlanMode", "AskUserQuestion"):
                            yield "adim", (oge.get("id"), _arac_ozeti(ad_arac, girdi), "aktif")
                        if ad_arac in ("Bash", "PowerShell"):
                            yield "komut", (oge.get("id"), girdi.get("command"), "başladı")
                    elif oge.get("type") == "tool_result":
                        yield "adim", (oge.get("tool_use_id"), None, "hata" if oge.get("is_error") else "tamam")
                        yield "komut", (oge.get("tool_use_id"), None, "başarısız" if oge.get("is_error") else "başarılı")
            elif tur == "rate_limit_event":
                bilgi = olay.get("rate_limit_info", {})
                doldu = bilgi.get("status") == "rejected"
                yield "kota", self.kota(bilgi)
            elif tur == "control_request":
                istek = olay["request"]
                if istek.get("subtype") != "can_use_tool":
                    self.yaz({"type": "control_response", "response": {
                        "subtype": "error", "request_id": olay["request_id"], "error": "Desteklenmeyen istek"}})
                    continue
                izin = self.izin(olay["request_id"], istek)
                if istek["tool_name"] == "ExitPlanMode":
                    self.izin_gonder(izin, False, "Plan kullanıcıya gösterildi. Uygulama, bekle.")
                    yield "plan", istek["input"].get("plan", "")
                    continue
                if self.mod == "planla" and izin.tur == "dosya":  # kendi plan dosyası serbest, proje değil
                    self.izin_gonder(izin, altinda(izin.baslik, ayar_klasoru() / "plans"))
                    continue
                yield "izin", izin
            elif tur == "result":
                # Claude aynı oturumun birikimli USD tahminini verir.
                toplam = olay.get("total_cost_usd")
                if isinstance(toplam, (int, float)) and self.onceki_usd is not None and toplam >= self.onceki_usd:
                    self.olcum["usd"] = toplam - self.onceki_usd
                self.onceki_usd = toplam if isinstance(toplam, (int, float)) else None
                if olcumler:
                    self.olcum["girdi"] = sum((u.get(k) or 0) for u in olcumler.values()
                                             for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                    self.olcum["cikti"] = sum(u.get("output_tokens") or 0 for u in olcumler.values())
                if olay.get("is_error") and not self.durduruldu:
                    ileti = olay.get("result") or "Claude isteği tamamlayamadı."
                    raise (KotaBitti if doldu else RuntimeError)(ileti)
                if not akti and olay.get("result"):
                    yield "metin", olay["result"]
                return

    @staticmethod
    def ayar_klasoru():
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")

    def kota_oku(self):
        """Claude Code'un kendi oturum anahtarıyla hesabın kullanım bilgisini okur. Mesaj göndermez, kota harcamaz.
        Anahtar dosyada yoksa (macOS anahtar zinciri) ya da süresi geçtiyse okunamaz; bir sonraki yanıt günceller."""
        try:
            oturum = json.loads((self.ayar_klasoru() / ".credentials.json").read_text(encoding="utf-8"))["claudeAiOauth"]
        except (OSError, ValueError, KeyError, TypeError):
            raise RuntimeError("Claude oturum bilgisi bulunamadı.") from None
        anahtar, bitis = oturum.get("accessToken"), oturum.get("expiresAt")
        if not anahtar or (isinstance(bitis, (int, float)) and bitis / 1000 < time.time()):
            raise RuntimeError("Claude oturum anahtarının süresi geçmiş; Claude bir kez çalışınca yenilenir.")
        istek = urllib.request.Request(self.KOTA_ADRESI, headers={
            "Authorization": f"Bearer {anahtar}", "anthropic-beta": "oauth-2025-04-20",
            "Content-Type": "application/json", "User-Agent": "araclar"})
        try:
            with urllib.request.urlopen(istek, timeout=15) as yanit:
                return self.hesap_kotasi(json.loads(yanit.read().decode("utf-8")))
        except (urllib.error.URLError, OSError, ValueError) as hata:
            raise RuntimeError(f"Claude kotası okunamadı: {hata}") from None

    @staticmethod
    def hesap_kotasi(veri):
        """Hesap uç noktası: {"five_hour": {"utilization": 23.0, "resets_at": "...Z"}, "seven_day": {...}}"""
        adlar = {"five_hour": "5 saat", "seven_day": "Haftalık"}
        sonuc = []
        for a, ad in adlar.items():
            p = veri.get(a)
            if not isinstance(p, dict) or not isinstance(p.get("utilization"), (int, float)):
                continue
            yenilenme = None
            if p.get("resets_at"):
                try:
                    yenilenme = int(datetime.fromisoformat(re.sub(r"\.\d+", "", str(p["resets_at"])).replace("Z", "+00:00")).timestamp())
                except ValueError:
                    pass
            sonuc.append(Kota(ad, round(p["utilization"]), yenilenme))
        return sonuc

    @staticmethod
    def kota(bilgi):
        adlar = {"five_hour": "5 saat", "seven_day": "Haftalık"}
        return [Kota(adlar[a], round(p.get("utilization", 0) * 100), p.get("resetsAt"))
                for a, p in (bilgi.get("unifiedWindows") or {}).items() if a in adlar]

    @staticmethod
    def izin(no, istek):
        ad, girdi = istek["tool_name"], istek.get("input") or {}
        ham = {"no": no, "girdi": girdi}
        if ad in ("Bash", "PowerShell"):
            return Izin("komut", girdi.get("command", ""), girdi.get("description", ""), ham, klasor=girdi.get("cwd"))
        if ad in ("Write", "Edit", "NotebookEdit"):
            ayrinti = girdi.get("content", girdi.get("new_source", ""))
            if ad == "Edit":
                ayrinti = "\n".join([*("- " + s for s in girdi.get("old_string", "").splitlines()),
                                     *("+ " + s for s in girdi.get("new_string", "").splitlines())])
            yol = girdi.get("file_path") or girdi.get("notebook_path", "")
            yeni = girdi.get("content") if ad == "Write" else None
            if ad == "Edit":
                yeni = yerine_koy(yol, girdi.get("old_string", ""), girdi.get("new_string", ""), girdi.get("replace_all"))
            return Izin("dosya", yol, ayrinti, ham, yeni=yeni)
        if ad.startswith("mcp__"):
            ad = " · ".join(ad.split("__", 2)[1:])
        return Izin("arac", ad, json.dumps(girdi, ensure_ascii=False, indent=1), ham)

    def izin_gonder(self, izin, kabul, neden=RET):
        yanit = ({"behavior": "allow", "updatedInput": izin.ham["girdi"]} if kabul
                 else {"behavior": "deny", "message": neden})
        self.yaz({"type": "control_response", "response": {
            "subtype": "success", "request_id": izin.ham["no"], "response": yanit}})

    def durdur_gonder(self):
        self.yaz({"type": "control_request", "request_id": uuid.uuid4().hex, "request": {"subtype": "interrupt"}})


ADAPTOR = ClaudeOturumu
