"""Codex adaptörü: codex app-server (0.179.0 ile denendi)."""
import json
import re
import uuid
from pathlib import Path

from . import temel
from .temel import BEKLEME, DisSohbet, Izin, Kota, KotaBitti, Oge, Oturum, Secenek, altinda

ISTEMCI = {"clientInfo": {"name": "araclar", "version": "0.7.0"}, "capabilities": {"experimentalApi": True}}


# Codex her komutu kabukla sarar. Yalnızca sistemin kendi kabuğu gizlenir, başka yoldaki program görünür kalır.
KABUK = re.compile(r'^(?:"C:\\{1,2}WINDOWS\\{1,2}System32\\{1,2}WindowsPowerShell\\{1,2}v1\.0\\{1,2}powershell\.exe" -Command'
                   r'|/(?:usr/)?bin/(?:ba|z)?sh -l?c) ', re.I)


def pencere_adi(dakika):
    return {300: "5 saat", 10080: "Haftalık"}.get(dakika, f"{dakika} dk")


class CodexOturumu(Oturum):
    BASLIK = "Codex"
    HARF, RENK, SIRA = "CX", "#1d1f23", 20
    KOMUT = "codex"
    GORSEL = True
    DENENEN = "0.179.0"
    SKILL_ONEKI = "$"
    SECENEKLER = {"efor": Secenek("Düşünme düzeyi", ("low", "medium", "high", "xhigh"))}
    # Otomatik yok: korumalı alan proje içindeki dosya silmeyi sormuyor, Codex'in kendi onaylayıcısı da
    # commit'i kullanıcıya sormadan onaylıyor (0.179.0'da denendi).
    KIPLER = {"planla": ("on-request", "read-only"), "sor": ("untrusted", "read-only"),
              "duzenle": ("untrusted", "workspace-write")}

    def _baglan(self):
        self.kanal = self.kanal_ac("app-server")
        self.kanal.istek("initialize", ISTEMCI)
        self.yaz({"method": "initialized", "params": {}})

    def baslat(self):
        if self.kanal is None:
            self._baglan()
        onay, alan = self.KIPLER[self.mod]
        ayar = {"cwd": str(self.kok), "approvalPolicy": onay, "approvalsReviewer": "user", "sandbox": alan}
        if self.mcp:
            ayar["config"] = {"mcp_servers": {ad: {"url": url} for ad, url in self.mcp.items()}}
        if self.model:
            ayar["model"] = self.model
        if self.kimlik:
            sonuc = self.kanal.istek("thread/resume", {"threadId": self.kimlik, "excludeTurns": True, **ayar})
        else:
            sonuc = self.kanal.istek("thread/start", ayar)
            if self.ad:  # Codex'in kendi sohbet listesinde bu adla görünür
                try:
                    self.kanal.istek("thread/name/set", {"threadId": sonuc["thread"]["id"], "name": self.ad[:120]})
                except RuntimeError:
                    pass
        self.kimlik, self.gercek_model = sonuc["thread"]["id"], sonuc["model"]

    @classmethod
    def _gecmis_kanali(cls):
        kanal = temel.Kanal([temel.calistirici(cls.KOMUT), "app-server"], Path.home())
        try:
            kanal.istek("initialize", ISTEMCI)
            kanal.gonder({"method": "initialized", "params": {}})
        except Exception:
            kanal.__exit__()
            raise
        return kanal

    @classmethod
    def gecmis_listesi(cls):
        sonuc, imlec = [], None
        with cls._gecmis_kanali() as kanal:
            for _ in range(30):
                sayfa = kanal.istek("thread/list", {"limit": 100, "cursor": imlec, "sortKey": "updated_at"})
                for t in sayfa.get("data") or []:
                    onizleme = " ".join((t.get("preview") or "").split())
                    sonuc.append(DisSohbet(t["id"], " ".join((t.get("name") or onizleme or "Adsız").split())[:120],
                                           t.get("cwd") or "", t.get("updatedAt") or t.get("createdAt") or 0,
                                           onizleme[:300], t.get("path") or ""))
                imlec = sayfa.get("nextCursor")
                if not imlec:
                    break
        return sonuc

    @classmethod
    def gecmis_oku(cls, kimlik):
        turlar, imlec = [], None
        with cls._gecmis_kanali() as kanal:
            for _ in range(200):
                sayfa = kanal.istek("thread/turns/list", {"threadId": kimlik, "itemsView": "full", "sortDirection": "asc",
                                                          "limit": 50, "cursor": imlec})
                for tur in sayfa.get("data") or []:
                    mesaj, yanit = [], []
                    for oge in tur.get("items") or []:
                        if oge.get("type") == "userMessage":
                            mesaj += [c.get("text", "") for c in oge.get("content") or [] if c.get("type") == "text"]
                        elif oge.get("type") in ("agentMessage", "plan") and oge.get("text"):
                            yanit.append(oge["text"])
                    if any(m.strip() for m in mesaj):
                        turlar.append(("\n".join(mesaj), "\n\n".join(yanit)))
                imlec = sayfa.get("nextCursor")
                if not imlec:
                    break
        return turlar

    def tur(self, mesaj):
        self.tur_no = None
        kip = {"mode": "plan" if self.mod == "planla" else "default",
               "settings": {"model": self.gercek_model, "reasoning_effort": self.secenekler.get("efor"), "developer_instructions": None}}
        sonuc = self.kanal.istek("turn/start", {"threadId": self.kimlik, "collaborationMode": kip,
                                                "input": [{"type": "text", "text": mesaj}]
                                                + [{"type": "localImage", "path": y} for y in self.gorseller]})
        with self.kilit:
            self.tur_no = sonuc["turn"]["id"]
            if self.durduruldu:
                self.durdur_gonder()
        akan, ogeler = set(), {}
        while True:
            olay = self.kanal.bekleyen.popleft() if self.kanal.bekleyen else self.kanal.satir_oku(BEKLEME)
            ad, p = olay.get("method"), olay.get("params") or {}
            if ad and "id" in olay:
                izin = self.izin(olay, p, ogeler)
                if izin is None:
                    self.yaz({"id": olay["id"], "error": {"code": -32601, "message": "Desteklenmeyen istek"}})
                elif self.mod == "planla":
                    self.izin_gonder(izin, False)
                elif self.mod == "duzenle" and self.duzenleme(ogeler.get(p.get("itemId"), {})):
                    self.izin_gonder(izin, True)
                else:
                    yield "izin", izin
            elif p.get("threadId", self.kimlik) != self.kimlik:
                continue
            elif ad == "item/agentMessage/delta":
                akan.add(p.get("itemId"))
                yield "metin", p["delta"]
            elif ad == "turn/plan/updated":
                adimlar = p.get("plan") or p.get("steps") or []
                if isinstance(adimlar, list):
                    liste = [{"baslik": str(x.get("step") or x.get("title") or "").strip()[:120],
                              "durum": {"completed": "tamam", "inProgress": "aktif", "in_progress": "aktif"}.get(x.get("status"), "bekliyor")}
                             for x in adimlar if isinstance(x, dict) and (x.get("step") or x.get("title"))]
                    if liste:
                        yield "adim_liste", liste
            elif ad == "item/started":
                oge = p["item"]
                ogeler[oge.get("id")] = oge
                if oge["type"] == "commandExecution":
                    cmd = KABUK.sub("", str(oge.get("command") or "")).strip()
                    yield "adim", (oge.get("id"), (cmd or "Komut çalışıyor")[:72], "aktif")
                    yield "komut", (oge.get("id"), oge.get("command"), "başladı")
                elif oge["type"] == "fileChange":
                    deg = [Path(d.get("path", "")).name for d in (oge.get("changes") or []) if d.get("path")]
                    yield "adim", (oge.get("id"), ("Düzenleniyor: " + ", ".join(deg[:3])) if deg else "Dosya düzenleniyor", "aktif")
                elif oge["type"] == "mcpToolCall":
                    yield "adim", (oge.get("id"), str(oge.get("tool") or oge.get("server") or "MCP aracı")[:72], "aktif")
                elif oge["type"] == "webSearch":
                    yield "adim", (oge.get("id"), f"Web: {str(oge.get('query') or '')[:56]}".strip(": "), "aktif")
            elif ad == "item/completed":
                oge = p["item"]
                if oge["type"] == "commandExecution":
                    basarili = oge.get("status") == "completed" and oge.get("exitCode", 0) == 0
                    yield "adim", (oge.get("id"), None, "tamam" if basarili else "hata")
                    yield "komut", (oge.get("id"), oge.get("command"), "başarılı" if basarili else "başarısız")
                elif oge["type"] in ("fileChange", "mcpToolCall", "webSearch"):
                    basarili = oge.get("status", "completed") != "failed"
                    yield "adim", (oge.get("id"), None, "tamam" if basarili else "hata")
                elif oge["type"] == "plan":
                    yield "plan", oge.get("text", "")
                elif oge["type"] == "agentMessage" and oge.get("id") not in akan:
                    yield "metin", oge.get("text", "")
            elif ad == "thread/tokenUsage/updated" and p.get("turnId") == self.tur_no:
                son = (p.get("tokenUsage") or {}).get("last") or {}
                if son.get("inputTokens") is not None and son.get("outputTokens") is not None:
                    for alan, kaynak in (("girdi", "inputTokens"), ("cikti", "outputTokens")):
                        self.olcum[alan] = self.olcum.get(alan, 0) + son[kaynak]
            elif ad == "account/rateLimits/updated":
                yield "kota", self.kota(p.get("rateLimits") or {})
            elif ad == "turn/completed":
                tur = p["turn"]
                if tur["status"] == "failed":
                    hata = tur.get("error") or {}
                    doldu = hata.get("codexErrorInfo") == "usageLimitExceeded"
                    raise (KotaBitti if doldu else RuntimeError)(hata.get("message") or "Codex isteği tamamlayamadı.")
                return

    def duzenleme(self, oge):
        """Proje içinde ekleme ya da değiştirme mi? Silme, taşıma, .git ve proje dışı kullanıcıya sorulur."""
        degisen = oge.get("changes") or []
        return oge.get("type") == "fileChange" and bool(degisen) and all(
            d["kind"]["type"] in ("add", "update") and not d["kind"].get("move_path")
            and altinda(self.kok / d["path"], self.kok) and not altinda(self.kok / d["path"], self.kok / ".git")
            for d in degisen)

    def skiller(self):
        veri = self.kanal.istek("skills/list", {"cwds": [str(self.kok)]})["data"]
        return [Oge(s["name"], aciklama=s.get("description", "")) for v in veri for s in v["skills"] if s.get("enabled", True)]

    def mcpler(self):
        return [Oge(m["name"], durum=m.get("runtimeStatus") or "") for m in self.kanal.istek("mcpServerStatus/list", {})["data"]]

    def modeller(self):
        return [Oge(m["id"], m.get("displayName", ""), m.get("description", ""))
                for m in self.kanal.istek("model/list", {})["data"] if not m.get("hidden")]

    def kota_oku(self):
        gecici = self.kanal is None
        try:
            if gecici:
                self._baglan()  # Kota sorgusu için sohbet açma.
            return self.kota(self.kanal.istek("account/rateLimits/read", {})["rateLimits"])
        finally:
            if gecici:
                self.kapat()

    @staticmethod
    def kota(limit):
        return [Kota(pencere_adi(p.get("windowDurationMins")), round(p.get("usedPercent", 0)), p.get("resetsAt"))
                for p in (limit.get("primary"), limit.get("secondary")) if p]

    @staticmethod
    def izin(olay, p, ogeler):
        ham = {"no": olay["id"]}
        if olay["method"] == "item/commandExecution/requestApproval":
            return Izin("komut", KABUK.sub("", p.get("command") or "Ağ erişimi"), p.get("reason") or "", ham, klasor=p.get("cwd"))
        if olay["method"] == "item/fileChange/requestApproval":
            degisen = ogeler.get(p.get("itemId"), {}).get("changes") or []
            return Izin("dosya", ", ".join(d.get("path", "") for d in degisen) or p.get("grantRoot") or "Dosya değişikliği",
                        "\n".join(d.get("diff", "") for d in degisen) or p.get("reason") or "", ham,
                        silme=any("delete" in str(d.get("kind", "")).lower() for d in degisen))
        ek = p.get("_meta") or {}
        if olay["method"] == "mcpServer/elicitation/request" and ek.get("codex_approval_kind") == "mcp_tool_call":
            return Izin("arac", f"{p['serverName']} · {ek.get('tool_name', '')}",
                        json.dumps(ek.get("tool_params") or {}, ensure_ascii=False, indent=1), {**ham, "mcp": True})
        return None

    def izin_gonder(self, izin, kabul):
        karar = "accept" if kabul else "decline"
        self.yaz({"id": izin.ham["no"], "result": {"action": karar, "content": {} if kabul else None}
                  if izin.ham.get("mcp") else {"decision": karar}})

    def durdur_gonder(self):
        if getattr(self, "tur_no", None):
            self.yaz({"id": uuid.uuid4().hex, "method": "turn/interrupt",
                      "params": {"threadId": self.kimlik, "turnId": self.tur_no}})


ADAPTOR = CodexOturumu
