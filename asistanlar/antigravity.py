"""Antigravity adaptörü: agy acp (1.6.1 ile denendi)."""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

from baglanti import gizli_surec_secenekleri
from cli_yolu import cli_ortami

from .acp import AcpOturumu
from .temel import RISKLI_KOMUTLAR, DisSohbet, Izin, Kota, altinda, calistirici, ozel_klasor, yerine_koy

KIMLIK = re.compile(r"[0-9a-fA-F-]{8,64}")
DAMGA = "araclar-paylasim.json"  # ana kayda en son yazılan sohbet dosyasının zamanı


def ana_klasor():
    """Antigravity CLI'nin kendi kaydı; `agy` sohbet listesini buradan okur."""
    return Path.home() / ".gemini" / "antigravity-cli"


def _sorgu(yol, sql, *arg):
    db = sqlite3.connect(Path(yol).resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        return db.execute(sql, arg).fetchall()
    finally:
        db.close()


def _kopyala(kaynak, hedef):
    """SQLite dosyasını açıkken de tutarlı kopyalar; hedef yarım kalmaz."""
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_name(hedef.name + ".araclar")
    gecici.unlink(missing_ok=True)
    a = sqlite3.connect(Path(kaynak).resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        b = sqlite3.connect(gecici)
        try:
            a.backup(b)
        finally:
            b.close()
    finally:
        a.close()
    os.replace(gecici, hedef)


def _zaman(metin, yedek=0):
    m = re.match(r"(\d{4}-\d\d-\d\d)[ T](\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:\d\d)?", str(metin or ""))
    if not m:
        return yedek
    try:
        return datetime.fromisoformat(f"{m[1]}T{m[2]}{(m[3] or '+00:00').replace('Z', '+00:00')}").timestamp()
    except ValueError:
        return yedek


def _uri_yolu(uri):
    try:
        return url2pathname(urlparse(uri).path) if str(uri).startswith("file:") else str(uri)
    except ValueError:
        return ""


def _parcala(govde, konumlar, kim):
    """Arama dizinindeki birleşik metni adımlara böler: [(adım, kim, metin)]."""
    veri = (govde or "").encode("utf-8") if isinstance(govde, str) else bytes(govde or b"")
    try:
        konum = json.loads(bytes(konumlar or b"[]").decode() if not isinstance(konumlar, str) else konumlar)
        konum = sorted((int(a), int(b)) for a, b in konum)
    except (ValueError, TypeError):
        konum = []
    if not konum:
        return [(0, kim, veri.decode("utf-8", "replace").strip())] if veri.strip() else []
    sinirlar = [b for _, b in konum] + [len(veri)]
    return [(adim, kim, veri[sinirlar[i]:sinirlar[i + 1]].decode("utf-8", "replace").strip())
            for i, (adim, _) in enumerate(konum)]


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

    @classmethod
    def gecmis_listesi(cls):
        ana = ana_klasor()
        ozet = ana / "conversation_summaries.db"
        if not ozet.is_file():
            return []
        try:
            metinler = dict(_sorgu(ozet, "SELECT c0, group_concat(coalesce(c13,'') || ' ' || coalesce(c14,''), ' ') "
                                         "FROM conversations_fts_content GROUP BY c0"))
        except sqlite3.Error:
            metinler = {}
        sonuc = []
        for no, baslik, onizleme, alanlar, zaman in _sorgu(
                ozet, "SELECT conversation_id, title, preview, workspace_uris, last_modified_time FROM conversation_summaries"):
            try:
                klasor = _uri_yolu((json.loads(alanlar or "[]") or [""])[0])
            except (ValueError, IndexError):
                klasor = ""
            dosya = ana / "conversations" / f"{no}.db"
            yedek = dosya.stat().st_mtime if dosya.is_file() else 0
            onizleme = " ".join((onizleme or "").split())
            sonuc.append(DisSohbet(no, " ".join((baslik or onizleme or "Adsız").split())[:120], klasor,
                                   _zaman(zaman, yedek), onizleme[:300], metin=metinler.get(no) or ""))
        return sonuc

    @classmethod
    def gecmis_oku(cls, kimlik):
        if not KIMLIK.fullmatch(kimlik or ""):
            raise ValueError("Antigravity sohbet kimliği geçersiz.")
        adimlar = []
        for parca, u_konum, a_konum, u_metin, a_metin in _sorgu(
                ana_klasor() / "conversation_summaries.db",
                "SELECT c1, c8, c9, c13, c14 FROM conversations_fts_content WHERE c0=? ORDER BY CAST(c1 AS INTEGER)", kimlik):
            if str(parca) == "-1":  # başlık satırı
                continue
            adimlar += _parcala(u_metin, u_konum, "k") + _parcala(a_metin, a_konum, "a")
        turlar = []
        for _, kim, metin in sorted(adimlar, key=lambda a: (a[0], a[1] == "a")):
            if kim == "k" and metin:
                turlar.append([metin, ""])
            elif kim == "a" and metin and turlar:
                turlar[-1][1] += ("\n\n" if turlar[-1][1] else "") + metin
        return [tuple(t) for t in turlar]

    @classmethod
    def gecmis_al(cls, kimlik, kayit):
        """Antigravity'deki sohbet Araçlar'ın ayrı ayar klasörüne kopyalanır; sürdükçe geri yazılır."""
        if not KIMLIK.fullmatch(kimlik or ""):
            raise ValueError("Antigravity sohbet kimliği geçersiz.")
        ana = ana_klasor()
        if not (ana / "conversations" / f"{kimlik}.db").is_file():
            raise ValueError("Antigravity sohbeti bulunamadı.")
        klasor = uuid.uuid4().hex
        ozel = ozel_klasor(Path(kayit) / "antigravity" / klasor)
        cls._esitle(ana, ozel / "antigravity-cli", kimlik)
        (ozel / DAMGA).write_text(json.dumps({kimlik: (ana / "conversations" / f"{kimlik}.db").stat().st_mtime}), "utf-8")
        return f"{klasor}:{kimlik}"

    @classmethod
    def dis_kimlik(cls, kimlik):
        return (kimlik or "").partition(":")[2]

    @staticmethod
    def _esitle(kaynak, hedef, no):
        _kopyala(kaynak / "conversations" / f"{no}.db", hedef / "conversations" / f"{no}.db")
        if (kaynak / "brain" / no).is_dir():
            shutil.copytree(kaynak / "brain" / no, hedef / "brain" / no, dirs_exist_ok=True)

    def ice_esitle(self, no):
        """Sohbet Antigravity'de sürdürüldüyse o hali alınır."""
        ana, ozel = ana_klasor() / "conversations" / f"{no}.db", self.klasor / "antigravity-cli" / "conversations" / f"{no}.db"
        try:
            if ana.is_file() and ana.stat().st_mtime > max(self._damga_oku(no), ozel.stat().st_mtime if ozel.is_file() else 0) + 1:
                self._esitle(ana_klasor(), self.klasor / "antigravity-cli", no)
        except (OSError, sqlite3.Error, shutil.Error):
            pass

    def disa_esitle(self):
        """Sohbet Antigravity'nin kendi listesinde de görünsün: ana kayda kopyalanır. Antigravity'de bu arada
        sürdürülmüşse onun hali korunur."""
        ana, no = ana_klasor(), getattr(self, "no", None)
        ozel = self.klasor / "antigravity-cli"
        if not no or not ana.is_dir() or not (ozel / "conversations" / f"{no}.db").is_file():
            return
        hedef = ana / "conversations" / f"{no}.db"
        try:
            if hedef.is_file() and hedef.stat().st_mtime > self._damga_oku(no) + 1:
                return
            self._esitle(ozel, ana, no)
            damga = self._damgalar()
            damga[no] = hedef.stat().st_mtime
            (self.klasor / DAMGA).write_text(json.dumps(damga), "utf-8")
        except (OSError, sqlite3.Error, shutil.Error):
            pass

    def _damgalar(self):
        try:
            return json.loads((self.klasor / DAMGA).read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def _damga_oku(self, no):
        return self._damgalar().get(no, 0)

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
        if eski := self.acp_kimligi():
            self.ice_esitle(eski)
        super().baslat()
        self.kimlik = f"{klasor}:{self.no}"

    def tur(self, mesaj):
        basla = time.time()
        try:
            yield from super().tur(mesaj)
        finally:
            self.disa_esitle()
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
        yol = calistirici(self.KOMUT)
        r = subprocess.run([yol, "usage", "--json"], env=cli_ortami(yol), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=25, stdin=subprocess.DEVNULL,
                           **gizli_surec_secenekleri(alt_surec=True))
        if r.returncode:
            raise RuntimeError("Antigravity kotası okunamadı.")
        sonuc = []
        for satir in json.loads(r.stdout)["response"].splitlines():
            alan = satir.split("\t")
            if len(alan) >= 3 and (kalan := re.match(r"(\d+)%", alan[2])):
                sure = "5 saat" if "Five Hour" in alan[1] else "Haftalık"
                yenilenme = None
                if len(alan) >= 4 and alan[3].strip():
                    try:
                        z = re.sub(r"\.\d+", "", alan[3].strip()).replace("Z", "+00:00")
                        yenilenme = int(datetime.fromisoformat(z).timestamp())
                    except ValueError:
                        pass
                sonuc.append(Kota(f"{alan[0]} · {sure}", 100 - int(kalan[1]), yenilenme))
        return sonuc


ADAPTOR = AntigravityOturumu
