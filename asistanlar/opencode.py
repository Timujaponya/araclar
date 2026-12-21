"""OpenCode adaptörü (ACP). Deneysel: bu depoda gerçek sürümle henüz denenmedi.

OpenCode'un varsayılan "build" modu sormadan yazar. Bu yüzden yazma, komut ve ağ izni açılışta "sor" yapılır."""
import json

from .acp import AcpOturumu
from .temel import Kanal, calistirici

IZINLER = {"permission": {"edit": "ask", "bash": "ask", "webfetch": "ask", "external_directory": "ask"}}


class OpenCodeOturumu(AcpOturumu):
    BASLIK = "OpenCode"
    SIRA, HARF, RENK = 50, "O", "#6b4fbb"
    KOMUT = "opencode"
    ARGLAR = ("acp",)
    DENEYSEL = True
    KIPLER = {"planla": "plan", "sor": "build"}

    def kanal_ac(self, *arglar):
        return Kanal([calistirici(self.KOMUT), *arglar], self.kok, ortam={"OPENCODE_CONFIG_CONTENT": json.dumps(IZINLER)})


ADAPTOR = OpenCodeOturumu
