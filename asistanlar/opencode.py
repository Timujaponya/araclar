"""OpenCode adaptörü (ACP). 2.6.6 ile denendi; 1.x için eski izin biçimi verilir (1.x yenisini reddeder).

OpenCode'un "build" ve "plan" modları varsayılan olarak dosya yazar ve komut çalıştırır, sormaz. Bu yüzden
yazma, komut, ağ ve proje dışı klasör izinleri açılışta "sor" yapılır.

OpenCode 2.x bütün istemcileri tek bir arka plan hizmetine bağlar ve ayarı o hizmeti ilk başlatan süreçten
alır. Hizmet Araçlar'dan önce açıldıysa buradaki "sor" kuralları uygulanmaz. Bu yüzden her açılışta hizmetin
gerçekte uyguladığı kurallar `opencode debug agents` ile okunur. Dosya yazma veya komut sormadan yapılacaksa
sohbet açılmaz ve kullanıcıya ne yapacağı söylenir."""
import json
import re
import subprocess
from fnmatch import fnmatchcase

from cli_yolu import cli_ortami

from .acp import AcpOturumu
from . import temel

SOR = ("edit", "shell", "webfetch", "websearch", "external_directory")
IZINLER = {"permissions": [{"action": a, "resource": "*", "effect": "ask"} for a in SOR]}
IZINLER_1 = {"permission": {"edit": "ask", "bash": "ask", "webfetch": "ask", "external_directory": "ask"}}  # 1.x 2.x biçimini reddeder
DENETLENEN = ("edit", "shell")  # sormadan yapılırsa sohbetin açılmadığı eylemler
ALT_AJANLAR = ("general", "explore")  # ana ajanın arka planda başlatabildiği yardımcılar
ORNEK_KAYNAK = "araclar-denetim/ornek.txt"  # dar bir izin deseni ("git status *") buna uymaz


def sonuc(kurallar, eylem, kaynak=ORNEK_KAYNAK):
    """OpenCode 2.x kuralı: eşleşen son kural kazanır, hiçbiri eşleşmezse sorulur."""
    etki = "ask"
    for kural in kurallar or []:
        if fnmatchcase(eylem, str(kural.get("action", ""))) and fnmatchcase(kaynak, str(kural.get("resource", ""))):
            etki = kural.get("effect", etki)
    return etki


def sormayanlar(ajanlar, adlar):
    """[(ajan, eylem)]: verilen ajanlarda sormadan izin verilen denetlenen eylemler."""
    bulunan = []
    for ajan in ajanlar or []:
        if isinstance(ajan, dict) and ajan.get("id") in adlar:
            bulunan += [(ajan["id"], e) for e in DENETLENEN if sonuc(ajan.get("permissions"), e) == "allow"]
    return bulunan


class OpenCodeOturumu(AcpOturumu):
    BASLIK = "OpenCode"
    SIRA, HARF, RENK = 50, "O", "#6b4fbb"
    KOMUT = "opencode"
    ARGLAR = ("acp",)
    DENEYSEL = True
    DENENEN = "2.6.6"
    KIPLER = {"planla": "plan", "sor": "build"}

    def ortam(self):
        return {"OPENCODE_CONFIG_CONTENT": json.dumps(IZINLER_1 if self.ana_surum() == 1 else IZINLER)}

    def calistir(self, *arglar, ortam=None):
        yol = temel.calistirici(self.KOMUT)
        return subprocess.run([yol, *arglar], cwd=self.kok, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60,
                              env=cli_ortami(yol, ortam),
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def ana_surum(self):
        if not hasattr(self, "_ana"):
            try:
                eslesme = re.search(r"(\d+)\.\d+\.\d+", self.calistir("--version").stdout)
            except (OSError, subprocess.SubprocessError):
                eslesme = None
            self._ana = int(eslesme.group(1)) if eslesme else 2
        return self._ana

    def kanal_ac(self, *arglar):
        self.izinleri_denetle()
        return temel.Kanal([temel.calistirici(self.KOMUT), *arglar], self.kok, ortam=self.ortam())

    def izinleri_denetle(self):
        """Arka plan hizmetinin kurallarını okur. 1.x'te bu komut yoktur ve ayar doğrudan uygulanır."""
        if self.ana_surum() < 2:
            return
        try:
            ajanlar = json.loads(self.calistir("debug", "agents", ortam=self.ortam()).stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            return
        if not isinstance(ajanlar, list):
            return
        acik = sormayanlar(ajanlar, (self.KIPLER[self.mod], *ALT_AJANLAR))
        if acik:
            eylem = {"edit": "dosya yazma", "shell": "komut çalıştırma"}
            ozet = ", ".join(sorted({eylem[e] for _, e in acik}))
            raise RuntimeError(
                f"OpenCode arka plan hizmeti Araçlar'ın izin ayarı olmadan çalışıyor; {ozet} sorulmadan yapılır. "
                "OpenCode pencerelerini kapatıp `opencode service stop` çalıştır ve sohbeti yeniden aç. "
                "Kalıcı çözüm için ~/.config/opencode/opencode.jsonc dosyana şu satırı ekle: "
                '"permissions": [{"action": "edit", "resource": "*", "effect": "ask"}, '
                '{"action": "shell", "resource": "*", "effect": "ask"}]')


ADAPTOR = OpenCodeOturumu
