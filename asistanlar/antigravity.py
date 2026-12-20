"""Antigravity adaptörü: agy acp (1.6.1 ile denendi)."""
import json
import re
import subprocess
import time
import uuid

from .acp import AcpOturumu
from .temel import RISKLI_KOMUTLAR, Izin, Kota, altinda, calistirici, ozel_klasor, yerine_koy


class AntigravityOturumu(AcpOturumu):
    """Antigravity proje dosyalarını sormadan yazar ve ACP sunucusu --settings'i okumaz. Bu yüzden her
    sohbet, modun sor kurallarını taşıyan kendi ayar klasörüyle açılır; kullanıcının ayarlarına dokunulmaz.
    Kimlik: <ayar klasörü>:<Antigravity oturumu>."""
    BASLIK = "Antigravity"
    RENK, SIRA = "#2450c8", 30
    KOMUT = "agy"
    YAZMAYI_DENETLE = True
    DENENEN = "1.6.1"
    KIPLER = {"planla": "plan", "sor": "default", "duzenle": "accept-edits", "otomatik": "auto"}

    def kurallar(self):
        hep = [f"mcp({ad}/*)" for ad in self.mcp] + ["write_file(*)"]
        if self.mod == "otomatik":  # Windows'ta kural komut satırının tamamıyla eşleşmeli
            kalip = "|".join(re.escape(k).replace(r"\ ", r"\s+") for k in RISKLI_KOMUTLAR)
            return hep + [rf"command(regex:(?i)(.*[^\w-])?({kalip})([^\w-].*)?)"]
        return hep + ["command(*)"]

    def arglar(self):
        return ("acp", "--gemini-dir", str(self.klasor))

    def acp_kimligi(self):
        return (self.kimlik or "").partition(":")[2]

    def baslat(self):
        klasor = (self.kimlik or uuid.uuid4().hex).partition(":")[0]
        if not re.fullmatch(r"[0-9a-f]{32}", klasor):
            raise ValueError("Antigravity oturum kimliği geçersiz.")
        self.klasor = ozel_klasor(self.kayit / "antigravity" / klasor)
        ayar = ozel_klasor(self.klasor / "antigravity-cli") / "settings.json"
        ayar.write_text(json.dumps({"permissions": {"ask": self.kurallar()}}, ensure_ascii=False), "utf-8")
        super().baslat()
        self.kimlik = f"{klasor}:{self.no}"

    def tur(self, mesaj):
        basla = time.time()
        yield from super().tur(mesaj)
        plan = self.klasor / "antigravity-cli" / "brain" / self.no / "implementation_plan.md"
        if self.mod == "planla" and not self.durduruldu and plan.is_file() and plan.stat().st_mtime >= basla - 2:
            yield "plan", plan.read_text("utf-8", errors="replace")

    def plan_dosyasi(self, yol):
        return altinda(yol, self.klasor)

    def izin(self, no, p):
        arac = p.get("toolCall") or {}
        ad, girdi = arac.get("name", ""), arac.get("args") or arac.get("rawInput") or {}
        ham = super().izin(no, p).ham
        if "CommandLine" in girdi:
            return Izin("komut", girdi["CommandLine"], girdi.get("toolSummary", ""), ham, klasor=girdi.get("Cwd") or girdi.get("cwd"))
        if "ServerName" in girdi and "ToolName" in girdi:
            return Izin("arac", f"{girdi['ServerName']} · {girdi['ToolName']}",
                        json.dumps(girdi.get("Arguments") or {}, ensure_ascii=False, indent=1), ham)
        yol = girdi.get("Path") or girdi.get("TargetFile")
        metin = json.dumps(girdi, ensure_ascii=False, indent=1)
        if yol and arac.get("kind") != "read" and not ad.startswith(("read", "view", "list")):
            yeni = girdi.get("Content")
            if yeni is None and "Target" in girdi and "Replacement" in girdi:
                yeni = yerine_koy(yol, girdi["Target"], girdi["Replacement"])
            return Izin("dosya", yol, girdi.get("Content") or metin, ham, yeni=yeni)
        return Izin("arac", arac.get("title") or ad, metin, ham)

    def kota_oku(self):
        """Akışta bildirilmez; ayrıca sorulur. Grup adı model ailesidir."""
        r = subprocess.run([calistirici(self.KOMUT), "usage", "--json"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=25, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            raise RuntimeError("Antigravity kotası okunamadı.")
        sonuc = []
        for satir in json.loads(r.stdout)["response"].splitlines():
            alan = satir.split("\t")
            if len(alan) >= 3 and (kalan := re.match(r"(\d+)%", alan[2])):
                sure = "5 saat" if "Five Hour" in alan[1] else "Haftalık"
                sonuc.append(Kota(f"{alan[0]} · {sure}", 100 - int(kalan[1])))
        return sonuc


ADAPTOR = AntigravityOturumu
