"""asistanlar/ testleri (gerçek asistan açmadan): python -m unittest test_asistanlar.py"""
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import patch

import asistanlar as o
from asistanlar import antigravity, temel
from asistanlar.gecis import Sohbet


class SahteKanal:
    """Sırayla olay verir; yazılanları saklar. Olay bir işlevse yazılanlarla çağrılır."""
    olaylar, yanitlar, son = [], {}, None

    def __init__(self, komut, kok, iptal=None):
        self.komut, self.giden, self.istekler = komut, [], []
        self.kuyruk, self.bekleyen = deque(self.olaylar), deque()
        self.surec, self.kapandi = self, False
        SahteKanal.son = self

    def poll(self):
        return None if self.kuyruk else 1

    def gonder(self, veri):
        self.giden.append(veri)
        tur = (veri.get("request") or {}).get("subtype")
        if tur in ("initialize", "mcp_status"):  # Claude'un açılış ve liste istekleri
            self.kuyruk.appendleft({"type": "control_response", "response": {
                "subtype": "success", "request_id": veri["request_id"], "response": self.yanitlar.get(tur, {})}})

    def satir_oku(self, sure):
        if not self.kuyruk:
            raise RuntimeError("Bağlantı erken kapandı.")
        olay = self.kuyruk.popleft()
        return olay(self) if callable(olay) else olay

    def istek(self, yontem, parametre):
        self.istekler.append((yontem, parametre))
        return self.yanitlar.get(yontem, {})

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.kapandi = True


class Temel(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.kok = Path(gecici.name).resolve()
        for ad, yeni in (("Kanal", SahteKanal), ("calistirici", lambda komut: komut)):
            yama = patch.object(temel, ad, yeni)
            yama.start()
            self.addCleanup(yama.stop)

    def ac(self, ajan, olaylar, yanitlar=None, **secenek):
        SahteKanal.olaylar, SahteKanal.yanitlar = olaylar, yanitlar or {}
        return o.oturum_ac(ajan, self.kok, kayit=self.kok / "kayit", **secenek)


def claude_izin(arac, girdi, no="i1"):
    return {"type": "control_request", "request_id": no,
            "request": {"subtype": "can_use_tool", "tool_name": arac, "input": girdi}}


BITTI = {"type": "result", "is_error": False, "result": "son"}


class DevirSenaryosu(Temel):
    def test_iki_kota_kesintisinden_sonra_ucuncu_asistan(self):
        SahteKanal.olaylar = [
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
             "id": "1", "input": {"command": "ls"}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "1"}]}},
            {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}},
            {"type": "result", "is_error": True, "result": "limit"}]
        s = Sohbet(self.kok, "claude", kayit=self.kok / "kayit")
        self.addCleanup(s.kapat)
        for ajan in ("claude", "codex"):
            if ajan == "codex":
                SahteKanal.yanitlar = CodexTestleri.YANIT
                SahteKanal.olaylar = [
                    {"method": "item/completed", "params": {"item": {"type": "commandExecution",
                     "command": "ls", "id": "2", "status": "completed", "exitCode": 0}}},
                    {"method": "item/agentMessage/delta", "params": {"delta": "kısmi yanıt"}},
                    {"method": "turn/completed", "params": {"turn": {"status": "failed",
                     "error": {"message": "usage limit", "codexErrorInfo": "usageLimitExceeded"}}}}]
                s.sec(ajan)
            sonuc = []
            with self.assertRaises(o.KotaBitti):
                for tur, veri in s.gonder("ilk hedef" if ajan == "claude" else "devral"):
                    if tur == "komut":
                        sonuc.append(veri[-1])
            self.assertIn("başarılı", sonuc)
        SahteKanal.yanitlar = AntigravityTestleri.YANIT
        SahteKanal.olaylar = [{"method": "session/update", "params": {"update": {
            "sessionUpdate": "tool_call", "toolCallId": "3", "kind": "execute", "title": "ls", "status": "completed"}}},
            AntigravityTestleri.bitir]
        s.sec("antigravity")
        self.assertIn(("komut", ("3", "ls", "başarılı")), list(s.gonder("tamamla")))
        giden = json.dumps(SahteKanal.son.giden, ensure_ascii=False)
        for metin in ("ilk hedef", "devral", "kısmi yanıt", "tamamla"):
            self.assertIn(metin, giden)


class YerelTestleri(Temel):
    def test_yalniz_kod_istegi(self):
        s = o.oturum_ac("ollama", self.kok)
        self.assertTrue(s.json_istendi("Yalnızca JSON döndür"))
        self.assertFalse(s.json_istendi("JSON nedir?"))
        self.assertTrue(s.yalniz_kod("Sadece kodu ver"))
        self.assertFalse(s.yalniz_kod("Sadece kodu ver\nYeni mesaj:\nAçıkla"))
        metin = "```python\nprint(4)\n```\nEk açıklama"
        self.assertEqual(s.kodu_ayir(metin), "print(4)")
        self.assertEqual(s.kodu_ayir(metin * 2), metin * 2)

    def test_yerel_akilli_secim_ve_olcum(self):
        s = o.oturum_ac("ollama", self.kok)
        def oku(yol, veri=None):
            if yol == "tags":
                yield {"models": [{"name": ad, "size": 1024} for ad in ("a", "coder", "other-cloud")]}
            elif yol == "show":
                yield {"model_info": {"x": 1}, "capabilities": ["completion"]}
            else:
                yield {"message": {"content": "test"}}
                yield {"done": True, "eval_count": 2, "prompt_eval_count": 5}
        s._oku = oku
        self.assertEqual(len(s.modeller()), 2)
        self.assertEqual(s.secim("özet"), "a")
        self.assertEqual(list(s.gonder("python kodu")), [("metin", "test"), ("bitti", "tamam")])
        self.assertEqual(s.gercek_model, "coder")
        self.assertEqual(s.olcum, {"girdi": 5, "cikti": 2, "usd": 0})
        s._oku = lambda yol, veri=None: iter([{"models": [{"name": "a", "size": 1}]} if yol == "tags"
                                            else {"remote_host": "test"}])
        with self.assertRaises(RuntimeError):
            list(s.gonder("özel mesaj"))

    def test_claude_birikimli_tutar(self):
        s = self.ac("claude", [dict(BITTI, total_cost_usd=0.1), dict(BITTI, total_cost_usd=0.3)])
        list(s.gonder("ilk"))
        self.assertAlmostEqual(s.olcum["usd"], 0.1)
        list(s.gonder("ikinci"))
        self.assertAlmostEqual(s.olcum["usd"], 0.2)


class ClaudeTestleri(Temel):
    def karar(self):
        return [g["response"]["response"]["behavior"] for g in SahteKanal.son.giden if g["type"] == "control_response"]

    def test_izin_kabul_ve_yanitsiz_ret(self):
        yaz = claude_izin("Write", {"file_path": "a.txt", "content": "bir"})
        with self.ac("claude", [{"type": "system", "session_id": "s1"}, yaz, claude_izin("Bash", {"command": "ls"}, "i2"), BITTI]) as s:
            gelen = []
            for tur, veri in s.gonder("merhaba"):
                gelen.append(tur)
                if tur == "izin" and veri.tur == "dosya":
                    self.assertEqual((veri.baslik, veri.ayrinti), ("a.txt", "bir"))
                    s.yanitla(veri, True)
            self.assertEqual(gelen, ["izin", "izin", "metin", "bitti"])
            self.assertEqual(self.karar(), ["allow", "deny"])
            self.assertEqual(s.kimlik, "s1")

    def test_proje_disina_yazma_her_modda_sorulur(self):
        for mod, beklenen in (("sor", ["a.txt", "../disari.txt", ".git/config"]), ("duzenle", ["../disari.txt", ".git/config"]),
                              ("otomatik", ["../disari.txt", ".git/config"])):
            with self.subTest(mod):
                s = self.ac("claude", [claude_izin("Write", {"file_path": y, "content": "x"}, y)
                                       for y in ("a.txt", "../disari.txt", ".git/config")] + [BITTI], mod=mod)
                self.assertIn("Write", s.kurallar())
                self.assertEqual([v.baslik for t, v in s.gonder("x") if t == "izin"], beklenen)
                self.assertEqual(self.karar(), ["deny" if mod == "sor" else "allow", "deny", "deny"])

    def test_otomatik_riskli_isleri_sorar(self):
        s = self.ac("claude", [BITTI], mod="otomatik", kimlik="eski")
        list(s.gonder("x"))
        komut = SahteKanal.son.komut
        kural = json.loads(komut[komut.index("--settings") + 1])["permissions"]["ask"]
        for beklenen in ("Bash(git commit *)", "PowerShell(git push *)", "Bash(rm *)", "PowerShell(Remove-Item *)"):
            self.assertIn(beklenen, kural)
        self.assertEqual(komut[-2:], ["--resume", "eski"])

    def test_plan_gosterilir_ama_uygulanmaz(self):
        plan = Path.home() / ".claude" / "plans" / "p.md"
        with patch.dict("os.environ"):
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
            s = self.ac("claude", [claude_izin("Write", {"file_path": str(plan)}),
                                   claude_izin("Write", {"file_path": str(self.kok / "a.txt")}),
                                   claude_izin("ExitPlanMode", {"plan": "1. yaz"}), BITTI], mod="planla")
            gelen = list(s.gonder("x"))
        self.assertIn(("plan", "1. yaz"), gelen)
        self.assertNotIn("izin", [t for t, _ in gelen])
        self.assertEqual(self.karar(), ["allow", "deny", "deny"])

    def test_kota_bitince_ayri_hata(self):
        kota = {"type": "rate_limit_event", "rate_limit_info": {
            "status": "rejected", "unifiedWindows": {"five_hour": {"utilization": 1.0, "resetsAt": 5}}}}
        s = self.ac("claude", [kota, {"type": "result", "is_error": True, "result": "limit"}])
        gelen = []
        with self.assertRaises(o.KotaBitti):
            for olay in s.gonder("x"):
                gelen.append(olay)
        self.assertEqual(gelen, [("kota", [o.Kota("5 saat", 100, 5)])])

    def test_durdur_kopma_ve_mod(self):
        parca = {"type": "stream_event", "event": {"delta": {"type": "text_delta", "text": "a"}}}
        s = self.ac("claude", [parca, claude_izin("Bash", {"command": "ls"}), {"type": "result", "is_error": True}])
        gelen = []
        for tur, veri in s.gonder("x"):
            gelen.append((tur, veri))
            if tur == "metin":
                with self.assertRaises(RuntimeError):
                    s.mod_sec("planla")
                s.durdur()
        self.assertEqual(gelen[-1], ("bitti", "durduruldu"))
        self.assertNotIn("izin", [t for t, _ in gelen])
        self.assertEqual(self.karar(), ["deny"])
        with self.assertRaises(o.BaglantiKoptu):
            list(s.gonder("süreç kapandı"))
        s.mod_sec("planla")
        self.assertEqual(s.mod, "planla")


class OnizlemeTestleri(Temel):
    def test_duzenlemenin_tam_hali(self):
        (self.kok / "a.txt").write_text("bir\niki\n", "utf-8")
        yol = str(self.kok / "a.txt")
        from asistanlar.claude import ClaudeOturumu
        izin = ClaudeOturumu.izin("i", {"tool_name": "Edit", "input": {"file_path": yol, "old_string": "iki", "new_string": "üç"}})
        self.assertEqual(izin.yeni, "bir\nüç\n")
        izin = ClaudeOturumu.izin("i", {"tool_name": "Edit", "input": {"file_path": yol, "old_string": "i", "new_string": "x"}})
        self.assertIsNone(izin.yeni)  # birden çok yerde geçiyor, tahmin edilmez

    def test_codex_kabugu_yalniz_sistem_yolunda_gizlenir(self):
        from asistanlar.codex import KABUK
        on = r'"C:\\WINDOWS\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -Command '
        self.assertEqual(KABUK.sub("", on + "dir"), "dir")
        self.assertEqual(KABUK.sub("", "/bin/bash -lc ls"), "ls")
        sahte = r'"C:\kotu\powershell.exe" -Command dir'
        self.assertEqual(KABUK.sub("", sahte), sahte)


class CodexTestleri(Temel):
    def test_tur_tokenleri(self):
        olay = {"method": "thread/tokenUsage/updated", "params": {"turnId": "u1", "tokenUsage": {
            "last": {"inputTokens": 3, "outputTokens": 1}}}}
        s = self.ac("codex", [olay, {"method": "turn/completed", "params": {"turn": {"status": "completed"}}}], self.YANIT)
        list(s.gonder("test"))
        self.assertEqual(s.olcum, {"girdi": 3, "cikti": 1})

    YANIT = {"thread/start": {"thread": {"id": "t1"}, "model": "m"}, "thread/resume": {"thread": {"id": "t1"}, "model": "m"},
             "turn/start": {"turn": {"id": "u1"}}}

    def test_izin_ve_dosya_farki(self):
        olaylar = [
            {"method": "item/started", "params": {"threadId": "t1", "item": {"id": "d", "type": "fileChange", "changes": [{"path": "a.txt", "diff": "+bir"}]}}},
            {"id": 7, "method": "item/fileChange/requestApproval", "params": {"threadId": "t1", "itemId": "d"}},
            {"id": 8, "method": "bilinmeyen/istek", "params": {}},
            {"method": "turn/completed", "params": {"threadId": "t1", "turn": {"status": "completed"}}}]
        s = self.ac("codex", olaylar, self.YANIT)
        for tur, veri in s.gonder("x"):
            if tur == "izin":
                self.assertEqual((veri.baslik, veri.ayrinti), ("a.txt", "+bir"))
                s.yanitla(veri, True)
        giden = SahteKanal.son.giden
        self.assertIn({"id": 7, "result": {"decision": "accept"}}, giden)
        self.assertTrue(any(g.get("id") == 8 and "error" in g for g in giden))
        ayar = dict(SahteKanal.son.istekler)["thread/start"]
        self.assertEqual((ayar["sandbox"], ayar["approvalPolicy"], ayar["approvalsReviewer"]), ("read-only", "untrusted", "user"))

    def test_otomatik_kapali(self):
        self.assertNotIn("otomatik", o.modlar("codex"))
        self.assertEqual(list(o.modlar("claude")), list(o.MODLAR))
        with self.assertRaisesRegex(ValueError, "Otomatik modu bu asistanda kapalı"):
            self.ac("codex", [], mod="otomatik")
        with self.assertRaises(ValueError):
            self.ac("codex", []).mod_sec("otomatik")

    def test_duzenlemede_yalniz_guvenli_degisiklik_sorulmaz(self):
        def degisiklik(no, yol, tur, **ek):
            return [{"method": "item/started", "params": {"threadId": "t1", "item": {
                        "id": str(no), "type": "fileChange", "changes": [{"path": str(yol), "diff": "", "kind": {"type": tur, **ek}}]}}},
                    {"id": no, "method": "item/fileChange/requestApproval", "params": {"threadId": "t1", "itemId": str(no)}}]
        olaylar = [*degisiklik(1, self.kok / "a.txt", "add"), *degisiklik(2, self.kok / "a.txt", "delete"),
                   *degisiklik(3, self.kok.parent / "a.txt", "add"), *degisiklik(4, self.kok / ".git" / "config", "update"),
                   *degisiklik(5, self.kok / "a.txt", "update", move_path="b.txt"),
                   {"method": "turn/completed", "params": {"threadId": "t1", "turn": {"status": "completed"}}}]
        s = self.ac("codex", olaylar, self.YANIT, mod="duzenle")
        self.assertEqual([v.ham["no"] for t, v in s.gonder("x") if t == "izin"], [2, 3, 4, 5])

    def test_kota_bitti(self):
        hata = {"message": "usage limit", "codexErrorInfo": "usageLimitExceeded"}
        s = self.ac("codex", [{"method": "turn/completed", "params": {"threadId": "t1", "turn": {"status": "failed", "error": hata}}}],
                    self.YANIT, kimlik="t1")
        with self.assertRaises(o.KotaBitti):
            list(s.gonder("x"))
        self.assertIn("thread/resume", dict(SahteKanal.son.istekler))


class AntigravityTestleri(Temel):
    YANIT = {"session/new": {"sessionId": "g1"}}

    @staticmethod
    def izin(girdi, no=3):
        return {"id": no, "method": "session/request_permission", "params": {
            "toolCall": {"name": "write_file", "args": girdi},
            "options": [{"kind": "allow_once", "optionId": "evet"}, {"kind": "reject_once", "optionId": "hayir"}]}}

    @staticmethod
    def bitir(kanal):
        return {"id": next(g["id"] for g in kanal.giden if g.get("method") == "session/prompt"), "result": {}}

    def secimler(self):
        return [g["result"]["outcome"]["optionId"] for g in SahteKanal.son.giden if "result" in g]

    def test_ayri_ayar_klasoru_ve_izin(self):
        s = self.ac("antigravity", [self.izin({"Path": "a.txt", "Content": "bir"}), self.bitir], self.YANIT)
        turler = [(t, getattr(v, "tur", v)) for t, v in s.gonder("x")]
        self.assertEqual(turler, [("izin", "dosya"), ("bitti", "tamam")])
        self.assertEqual(self.secimler(), ["hayir"])
        klasor, _, no = s.kimlik.partition(":")
        self.assertEqual(no, "g1")
        ayar = json.loads((self.kok / "kayit" / "antigravity" / klasor / "antigravity-cli" / "settings.json").read_text("utf-8"))
        self.assertEqual(ayar["permissions"]["ask"], ["write_file(*)", "command(*)"])
        with self.assertRaises(ValueError):
            self.ac("antigravity", [], kimlik="../../baska:g1").baslat()

    def test_planda_yalniz_kendi_klasoru(self):
        s = self.ac("antigravity", [], self.YANIT, mod="planla", kimlik="a" * 32)
        kendi = self.kok / "kayit" / "antigravity" / ("a" * 32) / "plan.md"
        SahteKanal.olaylar = [self.izin({"Path": str(kendi)}), self.izin({"Path": str(self.kok / "a.txt")}), self.bitir]
        self.assertEqual(list(s.gonder("x")), [("bitti", "tamam")])
        self.assertEqual(self.secimler(), ["evet", "hayir"])

    def test_otomatik_kural_kalibi(self):
        s = self.ac("antigravity", [], mod="otomatik")
        kalip = s.kurallar()[-1][len("command(regex:"):-1]
        for komut in ("git commit -m x", "cd a; git  push", "rm a.txt", "Remove-Item a", "echo a && del b"):
            self.assertRegex(komut, f"^(?:{kalip})$".replace("(?:(?i)", "(?i:"))
        for komut in ("git status", "npm run format", "python model.py", "git log"):
            self.assertNotRegex(komut, f"^(?:{kalip})$".replace("(?:(?i)", "(?i:"))


class SozlesmeTestleri(Temel):
    def test_her_adaptor(self):
        self.assertLessEqual({"claude", "codex", "antigravity"}, o.ADAPTORLER.keys())
        for ad, sinif in o.ADAPTORLER.items():
            with self.subTest(ad):
                self.assertTrue(sinif.BASLIK and sinif.KOMUT)
                self.assertIn("sor", sinif.KIPLER)
                self.assertLessEqual(sinif.KIPLER.keys(), o.MODLAR.keys())
                for yontem in ("baslat", "tur", "izin_gonder", "durdur_gonder"):
                    self.assertIsNot(getattr(sinif, yontem), getattr(o.Oturum, yontem))
                with self.assertRaises(ValueError):
                    sinif(self.kok, olmayan="x")

    def test_claude_hesap_kotasi(self):
        import io, json, time
        from unittest.mock import patch
        sinif = o.ADAPTORLER["claude"]
        veri = {"five_hour": {"utilization": 23.0, "resets_at": "2026-12-20T23:00:00.123456+00:00"},
                "seven_day": {"utilization": 41.4, "resets_at": "2026-12-25T10:00:00Z"}, "seven_day_opus": None}
        self.assertEqual(sinif.hesap_kotasi(veri), [o.Kota("5 saat", 23, 1797807600), o.Kota("Haftalık", 41, 1798192800)])
        ayar = self.kok / "claude-ayar"
        ayar.mkdir()
        s = sinif(self.kok)
        with patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(ayar)}):
            with self.assertRaises(RuntimeError):
                s.liste("kota")  # oturum dosyası yok
            (ayar / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
                "accessToken": "gizli", "expiresAt": (time.time() + 3600) * 1000}}), encoding="utf-8")
            istekler = []

            def ac(istek, timeout):
                istekler.append(istek)
                return io.BytesIO(json.dumps(veri).encode())
            with patch("urllib.request.urlopen", ac):
                self.assertEqual(s.liste("kota")[0].kullanilan, 23)
            self.assertIsNone(s.kanal)  # Claude süreci açılmadı, mesaj gönderilmedi
            self.assertEqual(istekler[0].get_header("Authorization"), "Bearer gizli")
            (ayar / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {
                "accessToken": "gizli", "expiresAt": (time.time() - 60) * 1000}}), encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "süresi"):
                s.liste("kota")

    def test_listeler_ve_secenek(self):
        s = self.ac("claude", [], {"initialize": {"commands": [{"name": "devir"}], "models": [{"value": "opus"}]},
                                   "mcp_status": {"mcpServers": [{"name": "m", "status": "connected"}]}}, efor="high")
        self.assertEqual([s.liste(x)[0].ad for x in ("skill", "model", "mcp")], ["devir", "opus", "m"])
        self.assertIn("--effort", SahteKanal.son.komut)
        self.assertIn("kota", type(s).ozellikler())  # akış dışında hesap uç noktasından okunur
        s = self.ac("codex", [], {**CodexTestleri.YANIT, "skills/list": {"data": [{"skills": [{"name": "devir"}]}]},
                                  "account/rateLimits/read": {"rateLimits": {"primary": {"usedPercent": 4, "windowDurationMins": 300}}}})
        self.assertEqual((s.liste("skill")[0].ad, s.liste("kota")), ("devir", [o.Kota("5 saat", 4)]))
        komutlar = {"method": "session/update", "params": {"update": {
            "sessionUpdate": "available_commands_update", "availableCommands": [{"name": "browser"}]}}}
        self.assertEqual(self.ac("antigravity", [komutlar], AntigravityTestleri.YANIT).liste("skill")[0].ad, "browser")

    def test_ortak_mcp_baglanir_ve_her_modda_sorulur(self):
        mcp = {"tarayici": "http://localhost:1/mcp"}
        s = self.ac("claude", [claude_izin("mcp__tarayici__browser_click", {"target": "e3"}), BITTI], mod="otomatik", mcp=mcp)
        self.assertEqual([v.baslik for t, v in s.gonder("x") if t == "izin"], ["tarayici · browser_click"])
        komut = SahteKanal.son.komut
        self.assertEqual(json.loads(komut[komut.index("--mcp-config") + 1])["mcpServers"]["tarayici"]["url"], mcp["tarayici"])
        self.assertIn("mcp__tarayici", json.loads(komut[komut.index("--settings") + 1])["permissions"]["ask"])
        istek = {"id": 4, "method": "mcpServer/elicitation/request", "params": {
            "threadId": "t1", "serverName": "tarayici", "_meta": {"codex_approval_kind": "mcp_tool_call", "tool_name": "browser_click"}}}
        s = self.ac("codex", [istek, {"method": "turn/completed", "params": {"threadId": "t1", "turn": {"status": "completed"}}}],
                    CodexTestleri.YANIT, mcp=mcp)
        for tur, veri in s.gonder("x"):
            if tur == "izin":
                self.assertEqual(veri.baslik, "tarayici · browser_click")
                s.yanitla(veri, True)
        self.assertIn({"id": 4, "result": {"action": "accept", "content": {}}}, SahteKanal.son.giden)
        self.assertIn("tarayici", dict(SahteKanal.son.istekler)["thread/start"]["config"]["mcp_servers"])
        s = self.ac("antigravity", [], AntigravityTestleri.YANIT, mod="otomatik", mcp=mcp)
        self.assertIn("mcp(tarayici/*)", s.kurallar())
        s.baslat()
        self.assertEqual(dict(SahteKanal.son.istekler)["session/new"]["mcpServers"][0]["name"], "tarayici")


ACP_SUNUCU = '''
import json, sys
def yaz(v): print(json.dumps(v), flush=True)
for satir in sys.stdin:
    v = json.loads(satir); y = v.get("method")
    if y == "session/new": yaz({"id": v["id"], "result": {"sessionId": "y1"}})
    elif y == "session/prompt":
        istem = v["id"]
        yaz({"id": 1, "method": "session/request_permission", "params": {
             "toolCall": {"kind": "execute", "title": "ls", "rawInput": {"command": "ls"}},
             "options": [{"kind": "allow_once", "optionId": "a"}, {"kind": "reject_once", "optionId": "r"}]}})
    elif y: yaz({"id": v["id"], "result": {}})
    else:
        yaz({"method": "session/update", "params": {"update": {
             "sessionUpdate": "agent_message_chunk", "content": {"text": v["result"]["outcome"]["optionId"]}}}})
        yaz({"id": istem, "result": {}})
'''
YENI_ASISTAN = '''
from asistanlar.acp import AcpOturumu

class YeniOturumu(AcpOturumu):
    BASLIK = "Yeni"
    KOMUT = "yeni"
    ARGLAR = ("sunucu.py",)
    KIPLER = {"sor": "default"}

ADAPTOR = YeniOturumu
'''


class YeniAsistanTesti(unittest.TestCase):
    def test_tek_dosyayla_gercek_surecte_calisir(self):
        with tempfile.TemporaryDirectory() as d:
            kok = Path(d).resolve()
            (kok / "sunucu.py").write_text(ACP_SUNUCU, "utf-8")
            paket = kok / "ek_asistanlar"
            paket.mkdir()
            (paket / "__init__.py").touch()
            (paket / "yeni.py").write_text(YENI_ASISTAN, "utf-8")
            with patch.object(sys, "path", [str(kok), *sys.path]), patch.object(temel, "calistirici", lambda k: sys.executable):
                bulunan = o.bul([str(paket)], "ek_asistanlar")
                self.assertEqual(list(bulunan), ["yeni"])
                gelen = []
                with bulunan["yeni"](kok) as s:
                    for tur, veri in s.gonder("x"):
                        gelen.append((tur, getattr(veri, "baslik", veri)))
                        if tur == "izin":
                            s.yanitla(veri, True)
            self.assertEqual(gelen, [("izin", "ls"), ("metin", "a"), ("bitti", "tamam")])


class GecisTestleri(Temel):
    def test_asistan_degisir_baglam_tasinir_ve_geri_donulur(self):
        SahteKanal.yanitlar = CodexTestleri.YANIT
        SahteKanal.olaylar = [{"type": "system", "session_id": "s1"}, {"type": "result", "result": "claude yanıtı"}]
        s = Sohbet(self.kok, "claude", mod="otomatik", kayit=self.kok / "kayit")
        list(s.gonder("ilk"))
        self.assertEqual(SahteKanal.son.giden[-1]["message"]["content"], "ilk")
        self.assertEqual(s.sec("codex"), "sor")  # Codex'te Otomatik yok
        SahteKanal.olaylar = [
            {"method": "item/agentMessage/delta", "params": {"threadId": "t1", "itemId": "m", "delta": "codex yanıtı"}},
            {"method": "turn/completed", "params": {"threadId": "t1", "turn": {"status": "completed"}}}]
        list(s.gonder("ikinci"))
        giden = dict(SahteKanal.son.istekler)["turn/start"]["input"][0]["text"]
        self.assertIn("Kullanıcı: ilk\n\nClaude Code: claude yanıtı", giden)
        self.assertTrue(giden.endswith("Yeni mesaj:\nikinci"))
        s = Sohbet(self.kok, durum=json.loads(json.dumps(s.durum())), kayit=self.kok / "kayit")
        s.sec("claude")
        SahteKanal.olaylar = [BITTI]
        list(s.gonder("üçüncü", skill="devir"))
        donus = SahteKanal.son.giden[-1]["message"]["content"]
        self.assertTrue(donus.startswith("/devir üçüncü"))
        self.assertIn("Codex: codex yanıtı", donus)
        self.assertNotIn("claude yanıtı", donus)
        self.assertEqual(SahteKanal.son.komut[-2:], ["--resume", "s1"])
        self.assertEqual(s.baglam(), "")


def agy_ozeti(yol, sohbetler):
    """Antigravity CLI'nin özet ve arama kaydının sınamada kullanılan kısmı."""
    db = sqlite3.connect(yol)
    db.execute("CREATE TABLE conversation_summaries (conversation_id text, title text, preview text, "
               "workspace_uris text, last_modified_time datetime)")
    db.execute("CREATE TABLE conversations_fts_content (id INTEGER PRIMARY KEY, " + ", ".join(f"c{i}" for i in range(15)) + ")")
    for no, baslik, klasor, parcalar in sohbetler:
        db.execute("INSERT INTO conversation_summaries VALUES (?,?,?,?,?)",
                   (no, baslik, "önizleme", json.dumps([Path(klasor).as_uri()]), "2026-12-18 22:37:25.0894882+00:00"))
        db.execute("INSERT INTO conversations_fts_content(c0, c1, c13, c14) VALUES (?,?,?,?)", (no, "-1", "", ""))
        for i, (u_konum, a_konum, u, a) in enumerate(parcalar):
            db.execute("INSERT INTO conversations_fts_content(c0, c1, c8, c9, c13, c14) VALUES (?,?,?,?,?,?)",
                       (no, str(i), json.dumps(u_konum).encode(), json.dumps(a_konum).encode(), u, a))
    db.commit()
    db.close()


def agy_sohbeti(yol, metin):
    yol.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(yol)
    db.execute("CREATE TABLE IF NOT EXISTS steps (idx integer PRIMARY KEY, payload text)")
    db.execute("INSERT INTO steps(payload) VALUES (?)", (metin,))
    db.commit()
    db.close()


def agy_adimlari(yol):
    db = sqlite3.connect(yol)
    try:
        return [r[0] for r in db.execute("SELECT payload FROM steps ORDER BY idx")]
    finally:
        db.close()


class DisGecmisTestleri(Temel):
    def setUp(self):
        super().setUp()
        self.ev = self.kok / "ev"
        yama = patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.ev / ".claude")})
        yama.start()
        self.addCleanup(yama.stop)
        yama = patch.object(antigravity, "ana_klasor", lambda: self.ev / ".gemini" / "antigravity-cli")
        yama.start()
        self.addCleanup(yama.stop)

    def test_arama_turkce_harf_ve_dosya_icerigi(self):
        dosya = self.kok / "k.jsonl"
        dosya.write_text('{"x": "İSTANBUL saat dilimi"}\n', "utf-8")
        oge = temel.DisSohbet("1", "Başlık", kaynak=str(dosya))
        for ara in ("istanbul", "ISTANBUL", "Saat", ""):
            self.assertTrue(temel.eslesir(oge, ara), ara)
        self.assertFalse(temel.eslesir(oge, "ankara"))
        self.assertTrue(temel.eslesir(temel.DisSohbet("2", "Işık ayarı"), "IŞIK"))

    def test_claude_gecmisi_ve_adi(self):
        klasor = self.ev / ".claude" / "projects" / "-proje"
        klasor.mkdir(parents=True)
        satirlar = [
            {"type": "user", "cwd": "/proje", "message": {"content": "Testi düzelt"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Düzelttim."}, {"type": "tool_use"}]}},
            {"type": "user", "cwd": "/proje", "message": {"content": [{"type": "tool_result", "content": "ok"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Testler geçti."}]}},
            {"type": "user", "isMeta": True, "message": {"content": "<system-reminder>x</system-reminder>"}},
            {"type": "assistant", "isSidechain": True, "message": {"content": [{"type": "text", "text": "alt görev"}]}},
            {"type": "user", "message": {"content": [{"type": "text", "text": "Commit at"}, {"type": "image"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": "Attım."}]}},
            {"type": "custom-title", "customTitle": "Test onarımı"}]
        (klasor / "abcdef12-0000.jsonl").write_text("\n".join(map(json.dumps, satirlar)) + "\nbozuk satır\n", "utf-8")
        (klasor / "bos-00000.jsonl").write_text(json.dumps({"type": "summary", "summary": "yalnızca özet"}) + "\n", "utf-8")
        liste = o.ADAPTORLER["claude"].gecmis_listesi()
        self.assertEqual([(d.kimlik, d.baslik, d.klasor, d.onizleme) for d in liste],
                         [("abcdef12-0000", "Test onarımı", "/proje", "Testi düzelt")])
        self.assertEqual(o.ADAPTORLER["claude"].gecmis_oku("abcdef12-0000"),
                         [("Testi düzelt", "Düzelttim.\n\nTestler geçti."), ("Commit at", "Attım.")])
        for kotu in ("../x", "yok-00000"):
            with self.assertRaises(ValueError):
                o.ADAPTORLER["claude"].gecmis_oku(kotu)
        self.ac("claude", [], ad="Sohbetim").baslat()
        self.assertEqual(SahteKanal.son.komut[-2:], ["--name", "Sohbetim"])
        self.ac("claude", [], ad="Sohbetim", kimlik="s1").baslat()
        self.assertNotIn("--name", SahteKanal.son.komut)

    def test_codex_gecmisi_ve_adi(self):
        SahteKanal.yanitlar = {
            "thread/list": {"data": [{"id": "t1", "name": None, "preview": "Merhaba  dünya", "cwd": "/p", "updatedAt": 5,
                                      "path": "/yok.jsonl"}], "nextCursor": None},
            "thread/turns/list": {"data": [{"items": [
                {"type": "userMessage", "content": [{"type": "text", "text": "Merhaba"}, {"type": "image"}]},
                {"type": "commandExecution"}, {"type": "agentMessage", "text": "Selam"}, {"type": "agentMessage", "text": "!"}]},
                {"items": [{"type": "userMessage", "content": []}]}], "nextCursor": None}}
        SahteKanal.olaylar = []
        liste = o.ADAPTORLER["codex"].gecmis_listesi()
        self.assertEqual([(d.kimlik, d.baslik, d.klasor, d.zaman) for d in liste], [("t1", "Merhaba dünya", "/p", 5)])
        self.assertEqual(o.ADAPTORLER["codex"].gecmis_oku("t1"), [("Merhaba", "Selam\n\n!")])
        self.assertTrue(SahteKanal.son.kapandi)
        s = self.ac("codex", [], {**CodexTestleri.YANIT, "thread/name/set": {}}, ad="Sohbetim")
        s.baslat()
        self.assertIn(("thread/name/set", {"threadId": "t1", "name": "Sohbetim"}), SahteKanal.son.istekler)

    def test_antigravity_gecmisi(self):
        ana = self.ev / ".gemini" / "antigravity-cli"
        ana.mkdir(parents=True)
        bir, iki = "ilk sorumu yaz", "ikinci soru"
        agy_ozeti(ana / "conversation_summaries.db", [("1234abcd-0000", "Dosyaya yaz", str(self.kok), [
            ([[0, 0], [4, len(bir.encode()) + 1]], [[1, 0]], f"{bir}\n{iki}\n", "Yazdım.\n"),
            ([], [[5, 0]], "", "İkinciye yanıt\n")])])
        liste = o.ADAPTORLER["antigravity"].gecmis_listesi()
        self.assertEqual([(d.kimlik, d.baslik, Path(d.klasor)) for d in liste], [("1234abcd-0000", "Dosyaya yaz", self.kok)])
        self.assertTrue(temel.eslesir(liste[0], "İKİNCİYE"))
        self.assertEqual(o.ADAPTORLER["antigravity"].gecmis_oku("1234abcd-0000"),
                         [(bir, "Yazdım."), (iki, "İkinciye yanıt")])
        with self.assertRaises(ValueError):
            o.ADAPTORLER["antigravity"].gecmis_oku("../x")

    def test_antigravity_ana_kayitla_esitlenir(self):
        ana = self.ev / ".gemini" / "antigravity-cli"
        agy_sohbeti(ana / "conversations" / "1234abcd-0000.db", "antigravity'de başladı")
        (ana / "brain" / "1234abcd-0000").mkdir(parents=True)
        (ana / "brain" / "1234abcd-0000" / "plan.md").write_text("plan", "utf-8")
        A = o.ADAPTORLER["antigravity"]
        kimlik = A.gecmis_al("1234abcd-0000", self.kok / "kayit")
        klasor, _, no = kimlik.partition(":")
        self.assertEqual((no, A.dis_kimlik(kimlik)), ("1234abcd-0000", "1234abcd-0000"))
        ozel = self.kok / "kayit" / "antigravity" / klasor / "antigravity-cli"
        self.assertEqual(agy_adimlari(ozel / "conversations" / f"{no}.db"), ["antigravity'de başladı"])
        self.assertTrue((ozel / "brain" / no / "plan.md").is_file())

        def yanit_ve_yaz(kanal):  # Antigravity turu kendi ayar klasörüne yazar
            agy_sohbeti(ozel / "conversations" / f"{no}.db", "araçlarda sürdü")
            return AntigravityTestleri.bitir(kanal)
        s = self.ac("antigravity", [yanit_ve_yaz], kimlik=kimlik)
        self.assertEqual(list(s.gonder("x")), [("bitti", "tamam")])
        self.assertEqual(agy_adimlari(ana / "conversations" / f"{no}.db"), ["antigravity'de başladı", "araçlarda sürdü"])
        self.assertFalse(list((ana / "conversations").glob("*.araclar")))
        # Antigravity'de sürdürülen sohbet, Araçlar yeniden açılınca alınır.
        agy_sohbeti(ana / "conversations" / f"{no}.db", "antigravity'de sürdü")
        zaman = time.time() + 10
        os.utime(ana / "conversations" / f"{no}.db", (zaman, zaman))
        s.kapat()
        self.ac("antigravity", [], kimlik=kimlik).baslat()
        self.assertEqual(agy_adimlari(ozel / "conversations" / f"{no}.db")[-1], "antigravity'de sürdü")

    def test_antigravity_yeni_sohbet_ana_kayda_yazilir_cakismada_ezilmez(self):
        ana = self.ev / ".gemini" / "antigravity-cli"
        ana.mkdir(parents=True)

        def yaz(metin):
            def olay(kanal):
                s = kanal.oturum
                agy_sohbeti(s.klasor / "antigravity-cli" / "conversations" / "g1.db", metin)
                return {"id": [g["id"] for g in kanal.giden if g.get("method") == "session/prompt"][-1], "result": {}}
            return olay
        s = self.ac("antigravity", [yaz("bir")], AntigravityTestleri.YANIT)
        s.baslat()
        SahteKanal.son.oturum = s
        list(s.gonder("x"))
        hedef = ana / "conversations" / "g1.db"
        self.assertEqual(agy_adimlari(hedef), ["bir"])
        agy_sohbeti(hedef, "antigravity")  # bu arada Antigravity'de yazıldı
        zaman = time.time() + 10
        os.utime(hedef, (zaman, zaman))
        SahteKanal.son.kuyruk.append(yaz("iki"))
        list(s.gonder("y"))
        self.assertEqual(agy_adimlari(hedef), ["bir", "antigravity"])


if __name__ == "__main__":
    unittest.main()
