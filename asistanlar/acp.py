"""Ajan İstemci Protokolü (ACP) konuşan asistanların ortak adaptörü.

ACP destekleyen yeni bir asistan için genellikle BASLIK, KOMUT, ARGLAR ve KIPLER yeterlidir.
"""
import json
import re
import time
import uuid

from .temel import BEKLEME, Izin, KotaBitti, Oge, Oturum, gorsel_oku


class AcpOturumu(Oturum):
    ARGLAR = ("acp",)

    def arglar(self):
        return self.ARGLAR

    def acp_kimligi(self):
        return self.kimlik

    def baslat(self):
        self.komutlar = self.no = None
        self.kanal = self.kanal_ac(*self.arglar())
        self.kanal.bildirim = lambda olay: self.komutlari_al((olay.get("params") or {}).get("update") or {})
        self.yetenek = self.kanal.istek("initialize", {
            "protocolVersion": 1, "clientInfo": {"name": "araclar", "version": "0.7.0"},
            "clientCapabilities": {"fs": {"readTextFile": False, "writeTextFile": False}, "terminal": False}}) or {}
        ortak = {"cwd": str(self.kok), "mcpServers": [
            {"type": "http", "name": ad, "url": url, "headers": []} for ad, url in self.mcp.items()]}
        eski = self.acp_kimligi()
        if eski:
            self.acilis = self.kanal.istek("session/load", {"sessionId": eski, **ortak}) or {}
            self.no = eski
        else:
            self.acilis = self.kanal.istek("session/new", ortak)
            self.no = self.acilis["sessionId"]
        self.kimlik = self.no
        self.ayarla("mode", self.KIPLER[self.mod])
        if self.model:
            self.ayarla("model", self.model)

    def ayar_secenekleri(self):
        """ACP'nin yeni "configOptions" alanı (OpenCode 2.x): {kimlik: seçenek}."""
        return {s.get("id"): s for s in self.acilis.get("configOptions") or [] if isinstance(s, dict)}

    def ayarla(self, ad, deger):
        """Mod veya modeli seçer. configOptions bildiren asistanda session/set_config_option, ötekilerde
        eski session/set_mode ve session/set_model kullanılır (OpenCode 2.x set_model'i tanımıyor)."""
        if ad in self.ayar_secenekleri():
            yanit = self.kanal.istek("session/set_config_option", {"sessionId": self.no, "configId": ad, "value": deger}) or {}
            if yanit.get("configOptions"):
                self.acilis["configOptions"] = yanit["configOptions"]
        elif ad == "mode":
            self.kanal.istek("session/set_mode", {"sessionId": self.no, "modeId": deger})
        else:
            self.kanal.istek("session/set_model", {"sessionId": self.no, "modelId": deger})

    def gorsel_alir(self):
        return bool(((self.yetenek.get("agentCapabilities") or {}).get("promptCapabilities") or {}).get("image"))

    def tur(self, mesaj):
        istek = uuid.uuid4().hex
        self.yaz({"jsonrpc": "2.0", "id": istek, "method": "session/prompt",
                  "params": {"sessionId": self.no, "prompt": [{"type": "text", "text": mesaj}] + [
                      {"type": "image", "mimeType": tur, "data": veri} for tur, veri in map(gorsel_oku, self.gorseller)]}})
        while True:
            olay = self.kanal.satir_oku(BEKLEME)
            ad, p = olay.get("method"), olay.get("params") or {}
            if not ad and olay.get("id") == istek:
                if "error" in olay:
                    ileti = olay["error"].get("message") or f"{self.BASLIK} isteği tamamlayamadı."
                    raise (KotaBitti if re.search(r"quota.{0,25}(?:exceed|exhaust|deplet|reached)|(?:exceed|exhaust).{0,20}quota|usage limit (?:reached|exceeded)", ileti, re.I)
                           else RuntimeError)(ileti)
                return
            if ad == "session/request_permission":
                izin = self.izin(olay["id"], p)
                if self.mod == "planla" and izin.tur == "dosya":
                    self.izin_gonder(izin, self.plan_dosyasi(izin.baslik))
                else:
                    yield "izin", izin
            elif ad and "id" in olay:
                self.yaz({"jsonrpc": "2.0", "id": olay["id"], "error": {"code": -32601, "message": "Desteklenmeyen istek"}})
            elif ad == "session/update":
                self.komutlari_al(p["update"])
                u = p["update"]
                if u.get("sessionUpdate") == "plan" and isinstance(u.get("entries"), list):
                    liste = [{"baslik": str(x.get("content") or "").strip()[:120],
                              "durum": {"completed": "tamam", "in_progress": "aktif"}.get(x.get("status"), "bekliyor")}
                             for x in u["entries"] if isinstance(x, dict) and x.get("content")]
                    if liste:
                        yield "adim_liste", liste
                if u.get("sessionUpdate") in ("tool_call", "tool_call_update"):
                    komut = (u.get("rawInput") or {}).get("command") if isinstance(u.get("rawInput"), dict) else None
                    if u.get("kind") == "execute" and not komut:
                        komut = u.get("title")
                    durum = {"completed": "başarılı", "failed": "başarısız"}.get(u.get("status"), "başladı")
                    adim_durum = {"completed": "tamam", "failed": "hata"}.get(u.get("status"), "aktif")
                    baslik = u.get("title") or komut or u.get("kind")
                    if baslik or adim_durum != "aktif":
                        yield "adim", (u.get("toolCallId"), str(baslik)[:80] if baslik else None, adim_durum)
                    if komut or durum != "başladı":
                        yield "komut", (u.get("toolCallId"), komut, durum)
                if p["update"].get("sessionUpdate") == "agent_message_chunk":
                    yield "metin", p["update"]["content"].get("text", "")

    def plan_dosyasi(self, yol):
        """Plan modunda asistanın kendi plan dosyası mı? Proje dosyaları hiçbir zaman yazılmaz."""
        return False

    def komutlari_al(self, guncelleme):
        if guncelleme.get("sessionUpdate") == "available_commands_update":
            self.komutlar = guncelleme.get("availableCommands") or []

    def skiller(self):
        son = time.monotonic() + 10
        while self.komutlar is None and (kalan := son - time.monotonic()) > 0:
            self.komutlari_al((self.kanal.satir_oku(kalan).get("params") or {}).get("update") or {})
        return [Oge(k["name"], aciklama=k.get("description", "")) for k in self.komutlar or []]

    def modeller(self):
        secenek = self.ayar_secenekleri().get("model")
        if secenek:
            return [Oge(m["value"], m.get("name", ""), m.get("description") or "")
                    for m in secenek.get("options") or [] if m.get("value")]
        return [Oge(m["modelId"], m.get("name", ""), m.get("description") or "")
                for m in (self.acilis.get("models") or {}).get("availableModels", [])]

    def izin(self, no, p):
        arac = p.get("toolCall") or {}
        girdi = arac.get("rawInput") or {}
        ham = {"no": no, "secenek": {s["kind"]: s["optionId"] for s in p.get("options", [])}}
        baslik = arac.get("title") or arac.get("name") or "Araç"
        metin = json.dumps(girdi, ensure_ascii=False, indent=1)
        if arac.get("kind") == "execute":
            return Izin("komut", str(girdi.get("command") or baslik), metin, ham, klasor=girdi.get("cwd"))
        if arac.get("kind") in ("edit", "delete", "move"):
            farklar = [i for i in arac.get("content") or [] if i.get("type") == "diff"]
            yollar = [i["path"] for i in farklar] or [y["path"] for y in arac.get("locations") or []]
            return Izin("dosya", ", ".join(yollar) or baslik, "\n".join(i.get("newText", "") for i in farklar) or metin, ham)
        return Izin("arac", baslik, metin, ham)

    def izin_gonder(self, izin, kabul):
        secim = izin.ham["secenek"].get("allow_once" if kabul else "reject_once")
        sonuc = {"outcome": "selected", "optionId": secim} if secim else {"outcome": "cancelled"}
        self.yaz({"jsonrpc": "2.0", "id": izin.ham["no"], "result": {"outcome": sonuc}})

    def durdur_gonder(self):
        if getattr(self, "no", None):
            self.yaz({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": self.no}})
